#include "DniproPawn.h"

#include "Camera/CameraTypes.h"
#include "DniproDistrict.h"
#include "ArcadeFX.h"
#include "AirLife.h"
#include "StreetVerge.h"
#include "RideSound.h"
#include "CityAudio.h"
#include "StreetRadio.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "Engine/DirectionalLight.h"
#include "Components/DirectionalLightComponent.h"
#include "EngineUtils.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/CommandLine.h"
#include "Misc/FileHelper.h"
#include "Misc/ConfigCacheIni.h"
#include "Misc/Parse.h"

namespace
{
using FValues=TArray<TSharedPtr<FJsonValue>>;
FVector2D XY(const FValues& A)
{
    return FVector2D(A[0]->AsNumber(),A[1]->AsNumber());
}
TArray<FVector2D> LinePoints(const FValues& Points)
{
    TArray<FVector2D> Result;
    Result.Reserve(Points.Num());
    for (const auto& Pair:Points) Result.Add(XY(Pair->AsArray()));
    return Result;
}
void PositionBody(const FDniproVehicle& Vehicle)
{
    Vehicle.Body->SetWorldLocationAndRotation(
        DniproSpace::Location(Vehicle.Position.X,Vehicle.Position.Y,Vehicle.Height),
        FRotator(0,FMath::RadiansToDegrees(Vehicle.Heading),0));
}
struct FReference
{
    double East,North,Departure,View,Pitch;
    const TCHAR* Name;
};
constexpr FReference Extra[]={
    {2191.87,752.57,283.685,302.,-.07,TEXT("Пляж БАМу • поміст")},
    {1535.12,280.51,286.,324.,.008,TEXT("2-й Вечірній провулок")},
    {1802.02,563.13,106.,60.,.024,TEXT("АТБ • сходи з боку ринку")}
};
}

FVector2D FDniproTransit::Sample(double D) const
{
    const double Total=Distances.Last();
    D=std::fmod(std::fmod(D,Total)+Total,Total);
    int32 End=1;
    while (End<Distances.Num()-1 && Distances[End]<D) ++End;
    const double T=(D-Distances[End-1])/FMath::Max(.00001,Distances[End]-Distances[End-1]);
    return Track[End-1]+(Track[End]-Track[End-1])*T;
}
void FDniproTransit::Update(double Time)
{
    const double D=Offset+Rate*Time;
    Vehicle.Position=Sample(D);
    const FVector2D Axis=Sample(D+2.5)-Sample(D-2.5);
    Vehicle.Heading=std::atan2(Axis.X,Axis.Y);
    PositionBody(Vehicle);
}

ADniproPawn::ADniproPawn()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("PlayerOrigin")));
    PrimaryActorTick.bCanEverTick=true;
    Effects=CreateDefaultSubobject<UArcadeFX>(TEXT("StreetEffects"));
    CityAudio=CreateDefaultSubobject<UCityAudio>(TEXT("CityAudio"));
    Radio=CreateDefaultSubobject<UStreetRadio>(TEXT("StreetRadio"));
    Soundscape=CreateDefaultSubobject<URideSound>(TEXT("RideSound"));
    CreateDefaultSubobject<UStreetVerge>(TEXT("StreetVerge"));
    CreateDefaultSubobject<UAirLife>(TEXT("AirLife"));
    bUseControllerRotationYaw=false;
    bFindCameraComponentWhenViewTarget=false;
    SpawnCollisionHandlingMethod=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
}

void ADniproPawn::BeginPlay()
{
    Super::BeginPlay();
    Ready=LoadScene();
    if (!Ready)
    {
        UE_LOG(LogTemp,Error,TEXT("Dnipro startup incomplete. Check map, materials and DniproData."));
        Notify(TEXT("Перевір DniproData та запусти Start.cmd"),3600);
        return;
    }
    Preferences(false);
    AudioPrefs(false);
    if (RadioEnabled) Radio->PlayPackaged();
    AudioStatus();
    ResetRide();
    int32 Pin=0;
    if (FParse::Value(FCommandLine::Get(),TEXT("DniproPin="),Pin)&&State.Pins.IsValidIndex(Pin-1))
        Travel(Pin-1);
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproClean"))) State.Hidden=true;
#if !UE_BUILD_SHIPPING
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproSurvey"))) Survey=0;
    {
        FString File;
        if (FParse::Value(FCommandLine::Get(),TEXT("DniproShots="),File) && FFileHelper::LoadFileToStringArray(Shots,*File) && Shots.Num())
            ShotIndex=0;
    }
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproBreakTest"))) BreakFrame=0;
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproCheck"))) TestTick=0;
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproFightTest"))) FightTick=0;
    if (FParse::Param(FCommandLine::Get(),TEXT("DniproFilm"))) FilmTick=0;
    DemoTest=FParse::Param(FCommandLine::Get(),TEXT("DniproImpactTest"));
    if (DemoTest || FParse::Param(FCommandLine::Get(),TEXT("DniproReel"))) DemoTick=0;
#endif
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_READY pins=%d cars=%d transit=%d"),State.Pins.Num(),Vehicles.Num()-1,Traffic.Num());
}

bool ADniproPawn::LoadScene()
{
    const auto Data=DniproSpace::Read(TEXT("world.json"));
    const auto Fleet=DniproSpace::Read(TEXT("fleet.json"));
    if (!Data||!Fleet) return false;
    for (TActorIterator<ADniproDistrict> It(GetWorld()); It; ++It) { City=*It; break; }
    if (!City) City=GetWorld()->SpawnActor<ADniproDistrict>();
    if (!City || !City->Load(*Data)) return false;
    auto AddPolys=[this](const FValues& List,bool Solid,bool Camera)
    {
        for (const auto& Poly:List)
        {
            std::vector<Dnipro::Point> Points;
            for (const auto& P:Poly->AsArray())
            {
                const FVector2D A=XY(P->AsArray());
                Points.push_back({A.X,A.Y});
            }
            Walls.add(std::move(Points),Solid,Camera);
        }
    };
    AddPolys(Data->GetArrayField(TEXT("buildings")),true,true);
    AddPolys(Data->GetArrayField(TEXT("solids")),true,false);
    AddPolys(Data->GetArrayField(TEXT("water")),true,false);
    AddPolys(Data->GetArrayField(TEXT("cameraWalls")),false,true);
    for (auto File:{TEXT("Models/beach.json"),TEXT("Models/lanes_detail.json")})
    {
        const auto Decoration=DniproSpace::Read(File);
        if (!Decoration) return false;
        AddPolys(Decoration->GetArrayField(TEXT("solids")),true,false);
    }
    // The first 42 places, then the three reference views (keys 5-7), then
    // the places of the wider map. Existing pin numbers never move.
    const auto& Places=Data->GetArrayField(TEXT("places"));
    if (Places.Num()<42) return false;
    auto AddPlace=[&](const TSharedPtr<FJsonValue>& Pin)
    {
        const auto& V=Pin->AsArray();
        State.Pins.Add(FDniproPin{XY(V),V[3]->AsString(),V[4]->AsNumber()});
    };
    for (int32 I=0;I<42;++I) AddPlace(Places[I]);
    for (const auto& Site:Extra)
        State.Pins.Add(FDniproPin{FVector2D(Site.East,Site.North),Site.Name,7});
    for (int32 I=42;I<Places.Num();++I) AddPlace(Places[I]);
    TArray<TArray<FVector2D>> Lanes;
    for (const auto& Road:Data->GetArrayField(TEXT("roads")))
    {
        const auto& R=Road->AsObject();
        if (R->GetStringField(TEXT("kind"))==TEXT("tram")) continue;
        auto P=LinePoints(R->GetArrayField(TEXT("pts")));
        if (R->GetNumberField(TEXT("width"))>=5.) Lanes.Add(P);
        const FString Kind=R->GetStringField(TEXT("kind"));
        const double Width=R->GetNumberField(TEXT("width"));
        const double Grit=(Kind==TEXT("path")||Kind==TEXT("track"))?.85:
            Width<4.?.42:Width<=5.?.26:.073;
        for (int32 K=1;K<P.Num();++K)
        {
            const FVector2D D=P[K]-P[K-1];
            if (D.Size()>.1) Streets.Add(FDniproStreet{P[K-1],D.GetSafeNormal(),D.Size(),Width,Grit});
        }
        State.Roads.Add(MoveTemp(P));
    }
    GPS.Build(Lanes,Walls);
    if (auto* Wildlife=FindComponentByClass<UAirLife>()) Wildlife->SeedVerges(*Data);
    if (!PreparePeople()) return false;
    Rider=City->Model(TEXT("Models/rider.dmesh"));
    auto& Honda=Vehicles.AddDefaulted_GetRef();
    Honda.Body=City->Model(TEXT("Models/scooter.dmesh"));
    Honda.Name=TEXT("Honda Tact AF24");
    Honda.Position=XY(Data->GetArrayField(TEXT("start")));
    Honda.Heading=Dnipro::departureYaw(4);
    // Measured on scooter.dmesh: seat top 80 cm (the hip joint sits 17 cm
    // over it), footboard 25 cm, grips
    // 29 cm either side at 99 cm.
    Honda.SeatHip=FVector(-26.,0.,97.);
    Honda.SeatHeel=FVector2D(7.,25.);
    Honda.SeatGrip=FVector(31.,98.,28.);
    if (!Rider||!Honda.Body||!LoadDamageScene()) return false;
    LoadWeapons();
    for (const auto& Entry:Fleet->GetArrayField(TEXT("cars")))
    {
        const auto& V=Entry->AsObject();
        auto& Car=Vehicles.AddDefaulted_GetRef();
        Car.Body=City->Model(V->GetStringField(TEXT("file")));
        if (!Car.Body) return false;
        Car.Name=V->GetStringField(TEXT("name"));
        Car.Position=FVector2D(V->GetNumberField(TEXT("x")),V->GetNumberField(TEXT("y")));
        Car.Heading=V->GetNumberField(TEXT("yaw"));
        Car.Height=V->GetNumberField(TEXT("lift"));
        Car.Width=V->GetNumberField(TEXT("width"));
        Car.Length=V->GetNumberField(TEXT("length"));
        auto Vec=[](const TArray<TSharedPtr<FJsonValue>>& A,int32 First=0)
        {
            return FVector(A.IsValidIndex(First)?A[First]->AsNumber():0.,A.IsValidIndex(First+1)?A[First+1]->AsNumber():0.,
                           A.IsValidIndex(First+2)?A[First+2]->AsNumber():0.);
        };
        const TSharedPtr<FJsonObject>* Wheels=nullptr;
        if (V->TryGetObjectField(TEXT("wheels"),Wheels))
        {
            const auto& Hubs=(*Wheels)->GetArrayField(TEXT("hubs"));
            for (int32 K=0;K<4 && K<Hubs.Num();++K) Car.WheelHubs[K]=Vec(Hubs[K]->AsArray());
            for (const auto& Span:(*Wheels)->GetArrayField(TEXT("spans")))
            {
                const auto& S=Span->AsArray();
                if (S.Num()==4)
                    Car.WheelSpans.Add(FIntVector4(int32(S[0]->AsNumber()),int32(S[1]->AsNumber()),
                                                   int32(S[2]->AsNumber()),int32(S[3]->AsNumber())));
            }
            if (Hubs.Num()!=4) Car.WheelSpans.Reset();
        }
        const TSharedPtr<FJsonObject>* Seat=nullptr;
        if (V->TryGetObjectField(TEXT("seat"),Seat))
        {
            Car.SeatHip=Vec((*Seat)->GetArrayField(TEXT("hip")));
            const FVector Heel=Vec((*Seat)->GetArrayField(TEXT("heel")));
            Car.SeatHeel=FVector2D(Heel.X,Heel.Y);
            Car.SeatGrip=Vec((*Seat)->GetArrayField(TEXT("grip")));
        }
    }
    Homes=Vehicles;
    const TCHAR* Files[]={TEXT("bus_a"),TEXT("bus_b"),TEXT("tram_a"),TEXT("tram_b")};
    const double Speeds[]={9.4,10.5,7.6,8.3},Offsets[]={10,34,1535,3508};
    for (int32 I=0;I<4;++I)
    {
        auto& Unit=Traffic.AddDefaulted_GetRef();
        Unit.Vehicle.Body=City->Model(FString::Printf(TEXT("Models/%s.dmesh"),Files[I]));
        if (!Unit.Vehicle.Body) return false;
        // A high-roof marshrutka, a Bogdan-type midibus and two Tatra T3SU, as
        // in the 2010 panoramas (tools/unreal/transit_detail.py).
        const double Lengths[]={6.6,7.,14.,14.},Widths[]={1.95,2.3,2.5,2.5};
        Unit.Vehicle.Width=Widths[I];
        Unit.Vehicle.Length=Lengths[I];
        Unit.Rate=Speeds[I];
        Unit.Offset=Offsets[I];
        Unit.Track=LinePoints(I<2?Data->GetArrayField(TEXT("buses"))[I]->AsArray():
                                  Data->GetArrayField(TEXT("tram")));
        if (Unit.Track.Num()<2) return false;
        if (!Unit.Track[0].Equals(Unit.Track.Last(),.001))
        {
            const FVector2D First=Unit.Track[0];
            Unit.Track.Add(First);
        }
        Unit.Distances.Add(0.);
        for (int32 N=1;N<Unit.Track.Num();++N)
            Unit.Distances.Add(Unit.Distances.Last()+FVector2D::Distance(Unit.Track[N],Unit.Track[N-1]));
        if (Unit.Distances.Last()<=0) return false;
        Unit.Update(0);
    }
    CityAudio->BindDistrict(*Data,Traffic,Neighbours);
    return true;
}

void ADniproPawn::Sync(bool Immediate,double Delta)
{
    auto& Sim=State.Sim;
    const FVector Flat=DniproSpace::Location(Sim.x,Sim.y,.112);
    const double Ground=City?City->GroundAt(FVector2D(Flat.X,Flat.Y))*.01:0.;
    if (Immediate) { FootZ=Ground; FootVz=0; FootAir=false; Sim.air=false; }
    // On foot the camera follows the feet, jumps included, a little damped.
    const double Target=Active<0?FootZ:Ground;
    GroundM=Immediate?Target:GroundM+(Target-GroundM)*(1.-std::exp(-Delta*9.));
    const FVector Pos=Flat+FVector(0,0,GroundM*100.);
    SetActorLocationAndRotation(Pos,FRotator(0,FMath::RadiansToDegrees(Sim.yaw),0));
    City->UpdateNeighborhood(Pos,Immediate);
    if (Active>=0)
    {
        auto& V=Vehicles[Active];
        V.Position=FVector2D(Sim.x,Sim.y);
        V.Heading=Sim.yaw;
        V.Height=.112+GroundM;
        PositionBody(V);
    }
    CameraPose=Sim.camera(Delta,[this](double X,double Y,double Radius){
        return Walls.blocked(X,Y,Radius,true)||OccupiedSet(X,Y,Radius,true);
    });
    if (Immediate) for (const auto& V:Vehicles) { PositionBody(V); V.Body->SetVisibility(true); }
    Vehicles[0].Body->SetVisibility(Active!=0 || PlayerBody.Avatar!=nullptr);
    if (Active>0) Vehicles[Active].Body->SetVisibility(!CameraPose.hide);
    Rider->SetVisibility(Active==0&&!CameraPose.hide&&!PlayerBody.Avatar);
    if (Active==0)
        Rider->SetWorldLocationAndRotation(Pos,FRotator(0,FMath::RadiansToDegrees(Sim.yaw),
            -Sim.steer*FMath::Min(19.,std::abs(Sim.speed)*1.5)));
    UpdateLife(Delta,Immediate);
    UpdateNineties(Delta);
    const FVector2D Forward(std::sin(Sim.yaw),std::cos(Sim.yaw));
    const FVector2D Contact=FVector2D(Sim.x,Sim.y)-Forward*(Active<0?0.:Active==0?.583:Vehicles[Active].Length*.307);
    const float Loose=Terrain(Contact);
    Soundscape->SetLooseSurface(Loose);
    if (Active>=0)
    {
        const FVector Axis(Forward.Y,Forward.X,0.);
        Effects->TireTrail(DniproSpace::Location(Contact.X,Contact.Y,.112+GroundM),Axis*(100.*Sim.speed),
            Loose,Active==0,float(Delta),Axis);
    }
    else if (!FootAir && !Immediate)
    {
        // A puff of dust at each footfall; strides lengthen as he speeds up.
        const double V=std::abs(Sim.speed);
        StepDist+=V*Delta;
        const double Step=FMath::Lerp(.72,1.6,FMath::Clamp((V-1.7)/4.,0.,1.));
        if (V>.4 && StepDist>Step)
        {
            StepDist=0;
            const FVector Axis(Forward.Y,Forward.X,0.);
            Effects->Footfall(DniproSpace::Location(Sim.x,Sim.y,FootZ+.02),Axis*(100.*V),Loose,
                FMath::Clamp(float((V-1.)/5.),0.f,1.f));
        }
    }
    AnimateSet(Delta);
    PoseVehicles(Delta);
    TickDamageScene(Delta);
}

void ADniproPawn::Daylight(bool Evening)
{
    Golden=Evening;
    if (City) City->LightDistrict(Evening);
    Notify(Evening?TEXT("Вечірнє сонце"):TEXT("Полудень"),1.5f);
}

void ADniproPawn::CalcCamera(float DeltaTime,FMinimalViewInfo& OutResult)
{
    if (!Ready) { Super::CalcCamera(DeltaTime,OutResult); return; }
    int32 W=0,H=0;
    if (auto* PC=Cast<APlayerController>(GetController())) PC->GetViewportSize(W,H);
    const double Aspect=W>0 && H>0?double(W)/H:16./9.;
    const auto& C=CameraPose;
    OutResult.Location=DniproSpace::Location(C.x,C.y,C.height+GroundM);
    OutResult.Rotation=FRotator(FMath::RadiansToDegrees(C.pitch),FMath::RadiansToDegrees(C.yaw),0);
    if (!C.hide && State.Sim.mode==0) OutResult.Rotation.Pitch-=Active>0?1.1:2.5;
    if (Shake>0)
    {
        OutResult.Rotation.Pitch+=Shake*std::sin(Shake*68.);
        OutResult.Rotation.Roll+=Shake*.38*std::cos(Shake*97.);
    }
    OutResult.FOV=float(FMath::RadiansToDegrees(2.*std::atan(Aspect*std::tan(FMath::DegreesToRadians(C.fov)*.5))));
    OutResult.AspectRatio=float(Aspect);
    OutResult.bConstrainAspectRatio=false;
    OutResult.PostProcessBlendWeight=1.f;
    auto& PP=OutResult.PostProcessSettings;
    PP.bOverride_AutoExposureBias=true;
    PP.AutoExposureBias=Golden?.11f:.045f;
    PP.bOverride_AutoExposureSpeedUp=true;
    PP.bOverride_AutoExposureSpeedDown=true;
    PP.AutoExposureSpeedUp=5.f;
    PP.AutoExposureSpeedDown=4.f;
    PP.bOverride_ColorGammaShadows=true;
    PP.ColorGammaShadows=FVector4(1.,1.013,1.03,1.035);
    PP.bOverride_ColorSaturation=true;
    // Washed-out, cold and a little green: Soviet film stock, sodium lamps,
    // a camcorder of the nineties.
    PP.ColorSaturation=FVector4(1.,.965,.99,Golden?.8:.72);
    PP.bOverride_ColorContrast=true;
    PP.ColorContrast=FVector4(1.,1.,1.,1.07);
    PP.bOverride_AmbientOcclusionIntensity=true;
    PP.AmbientOcclusionIntensity=1.10f;
    PP.bOverride_AmbientOcclusionQuality=true;
    PP.AmbientOcclusionQuality=85.f;
    PP.bOverride_AmbientOcclusionRadiusInWS=true;
    PP.AmbientOcclusionRadiusInWS=true;
    PP.bOverride_AmbientOcclusionRadius=true;
    PP.AmbientOcclusionRadius=86.f;
    PP.bOverride_VignetteIntensity=true;
    PP.VignetteIntensity=.34f;
    PP.bOverride_BloomIntensity=true;
    PP.BloomIntensity=Golden?.21f:.09f;
    // Photographic response. Local exposure keeps sunlit plaster and the shade
    // under balconies and crowns inside one frame, as a phone camera does.
    PP.bOverride_LocalExposureHighlightContrastScale=true;
    PP.LocalExposureHighlightContrastScale=Golden?.74f:.8f;
    PP.bOverride_LocalExposureShadowContrastScale=true;
    PP.LocalExposureShadowContrastScale=Golden?.88f:.93f;
    PP.bOverride_LocalExposureDetailStrength=true;
    PP.LocalExposureDetailStrength=1.f;
    // A slightly longer shoulder holds the clouds; the toe stays deep.
    PP.bOverride_FilmSlope=true;
    PP.FilmSlope=.86f;
    PP.bOverride_FilmToe=true;
    PP.FilmToe=.56f;
    PP.bOverride_FilmShoulder=true;
    PP.FilmShoulder=.23f;
    PP.bOverride_WhiteTemp=true;
    PP.WhiteTemp=Golden?6350.f:6450.f;
    PP.bOverride_ColorGainShadows=true;
    PP.ColorGainShadows=FVector4(.95,1.,.97,1.);
    PP.bOverride_ColorGainHighlights=true;
    PP.ColorGainHighlights=FVector4(1.02,1.,.93,1.);
    // Lens and sensor: faint grain, a little fringe at the edges, short shutter.
    PP.bOverride_FilmGrainIntensity=true;
    PP.FilmGrainIntensity=.085f;
    PP.bOverride_SceneFringeIntensity=true;
    PP.SceneFringeIntensity=.24f;
    PP.bOverride_ChromaticAberrationStartOffset=true;
    PP.ChromaticAberrationStartOffset=.45f;
    PP.bOverride_MotionBlurAmount=true;
    PP.MotionBlurAmount=C.hide?0.f:.3f;
    PP.bOverride_MotionBlurMax=true;
    PP.MotionBlurMax=1.4f;
    OutResult.ProjectionMode=ECameraProjectionMode::Perspective;
}

// Feet on foot: a jump, gravity, stepping off a ledge, and stairs and kerbs
// taken in stride. Heights in metres; the ground comes from the district.
void ADniproPawn::Hop(double Dt,bool Jump)
{
    auto& Sim=State.Sim;
    const FVector Flat=DniproSpace::Location(Sim.x,Sim.y,0.);
    const double Ground=City?City->GroundAt(FVector2D(Flat.X,Flat.Y))*.01:0.;
    if (Active>=0)
    {
        FootZ=Ground; FootVz=0; FootAir=false; Sim.air=false;
        return;
    }
    if (Jump && !FootAir)
    {
        // A standing jump clears about 0.4 m, a running one a little more.
        FootVz=2.85+.35*FMath::Min(1.,std::abs(Sim.speed)/6.);
        FootAir=true;
    }
    if (FootAir)
    {
        FootVz-=9.81*Dt;
        FootZ+=FootVz*Dt;
        if (FootZ<=Ground)
        {
            const double Hit=-FootVz;
            FootZ=Ground;
            FootVz=0;
            FootAir=false;
            if (Hit>4.) Shake=FMath::Max(Shake,FMath::Min(.5,(Hit-4.)*.09));
            // A drop of more than about 2.5 m puts him on the ground for a moment.
            if (Hit>7.) Stagger=FMath::Min(2.2,.9+(Hit-7.)*.25);
            if (Effects)
            {
                const float Loose=Terrain(FVector2D(Sim.x,Sim.y));
                const FVector Foot=DniproSpace::Location(Sim.x,Sim.y,FootZ+.02);
                const FVector Ahead(std::cos(Sim.yaw),std::sin(Sim.yaw),0.);
                Effects->Footfall(Foot,Ahead*(100.*Sim.speed),Loose,FMath::Clamp(float(Hit/6.),.4f,1.f));
            }
        }
    }
    else if (Ground<FootZ-.32) { FootAir=true; FootVz=0; }
    else FootZ+=(Ground-FootZ)*(1.-std::exp(-Dt*18.));
    Sim.air=FootAir;
}

bool ADniproPawn::Busy(double X,double Y,double R,int32 Ignore) const
{
    if (Walls.blocked(X,Y,R)||OccupiedSet(X,Y,R)) return true;
    const auto Touch=[&](const FDniproVehicle& V){
        return Dnipro::RoadRules::touches(X,Y,R,V.Position.X,V.Position.Y,V.Heading,V.Width,V.Length);
    };
    for (int32 I=0;I<Vehicles.Num();++I) if (Ignore!=I && Touch(Vehicles[I])) return true;
    for (const auto& Bus:Traffic) if (Touch(Bus.Vehicle)) return true;
    return false;
}

void ADniproPawn::Ride(int32 Index)
{
    Active=Index;
    auto& V=Vehicles[Index];
    auto& Sim=State.Sim;
    Sim.ride=true;
    Sim.car=Index>0;
    Sim.carLength=V.Length;
    if (Sim.car)
    {
        const bool Van=V.Name.Contains(TEXT("Фургон"));
        const bool Hatch=V.Name.Contains(TEXT("2109"));
        Sim.carTop=Van?21.8:Hatch?31.:27.5;
        Sim.carAccel=Van?3.8:Hatch?6.25:5.3;
        Sim.carBrake=Van?8.7:10.;
        Sim.carTurn=Van?.55:.6;
    }
    Sim.reset(V.Position.X,V.Position.Y,V.Heading);
    State.VehicleName=V.Name;
    Sync(true,0);
}

void ADniproPawn::ChangeSeat(bool CarsOnly)
{
    auto& Sim=State.Sim;
    if (Active>=0 && std::abs(Sim.speed)>1.1) { Notify(TEXT("Спочатку зупинись")); return; }
    if (Active>=0 && !CarsOnly)
    {
        const auto& V=Vehicles[Active];
        for (const double A:{-90.,90.,180.,0.})
        {
            const double H=V.Heading+FMath::DegreesToRadians(A);
            const double D=(FMath::Abs(A)==90.?V.Width:V.Length)*.5+.68;
            const double X=Sim.x+D*std::sin(H),Y=Sim.y+D*std::cos(H);
            if (Busy(X,Y,.31,-1)) continue;
            Active=-1;
            Sim.ride=Sim.car=false;
            Sim.reset(X,Y,V.Heading);
            State.VehicleName=TEXT("Пішки");
            Sync(true,0);
            Notify(TEXT("F — сісти поруч • Shift — біг • Пробіл — стрибок"));
            return;
        }
        Notify(TEXT("Потрібне вільне місце для виходу"));
        return;
    }
    if (Active>0) { Notify(TEXT("F — вийти з авто")); return; }
    double Best=CarsOnly?14.:4.;
    int32 Choice=-1;
    const FVector2D Here(Sim.x,Sim.y);
    for (int32 I=CarsOnly?1:0;I<Vehicles.Num();++I)
    {
        const auto& V=Vehicles[I];
        const double D=FVector2D::Distance(Here,V.Position);
        if (D>Best) continue;
        bool Clear=true;
        for (double U=.35;U<D;U+=.38)
        {
            const auto P=Here+(V.Position-Here)*(U/D);
            if (Walls.blocked(P.X,P.Y,.18)) { Clear=false; break; }
        }
        if (Clear) { Best=D; Choice=I; }
    }
    if (Choice<0) { Notify(TEXT("Підійди ближче до транспорту")); return; }
    Ride(Choice);
    Notify(State.VehicleName);
}

void ADniproPawn::Notify(const FString& Line,float Duration)
{
    State.Notice=Line;
    NoticeTime=Duration;
}

void ADniproPawn::Target(const FVector2D& P,const FString& Name)
{
    State.Target=P;
    State.TargetName=Name;
    State.HasTarget=!Name.IsEmpty();
    State.Route.Reset();
    NavTime=0;
}

void ADniproPawn::Travel(int32 Index,bool Tour)
{
    if (State.JobIndex>=0) { Notify(TEXT("Спочатку заверши доставку")); return; }
    if (!State.Pins.IsValidIndex(Index)) return;
    if (State.Studio) Studio(false);
    FVector2D At=State.Pins[Index].At;
    const int32 Pin=Index+1;
    const auto* Site=Index>=42 && Index<42+int32(UE_ARRAY_COUNT(Extra))?&Extra[Index-42]:nullptr;
    const double Heading=Tour?Dnipro::TourYaw:Site?Dnipro::mapYaw(Site->Departure):Dnipro::departureYaw(Pin);
    if (Busy(At.X,At.Y,.59,0))
    {
        bool Found=false;
        for (int32 D=1;D<=6&&!Found;++D) for (int32 A=0;A<12;++A)
        {
            const auto P=At+FVector2D(std::sin(A*PI/6.),std::cos(A*PI/6.))*D;
            if (!Busy(P.X,P.Y,.65,0)) { Found=true; At=P; break; }
        }
        if (!Found) { Notify(TEXT("Місце зайняте")); return; }
    }
    State.MapOpen=false;
    State.TourIndex=Tour?0:-1;
    State.Selected=Index;
    Vehicles[0].Position=At;
    Vehicles[0].Heading=Heading;
    Ride(0);
    if (!Tour && (Site || Dnipro::scenicPin(Pin)))
    {
        State.Sim.inspectAt(Pin,Site?Dnipro::mapYaw(Site->View):Dnipro::scenicYaw(Pin));
        if (Site) State.Sim.tilt=Site->Pitch+.109;
        Sync(true,0);
    }
    Target(FVector2D::ZeroVector,TEXT(""));
    Notify(Tour?FString(TEXT("АТБ → гаражі → школа №19 → АТБ")):State.Pins[Index].Name);
    UpdateTask(0);
}

void ADniproPawn::ResetRide()
{
    State.JobIndex=State.TourIndex=-1;
    State.Sim.mode=0;
    State.Sim.zoom=1.;
    State.Seconds=0;
    ResetVehicleDamage();
    ResetDamageScene();
    Vehicles=Homes;
    State.Selected=3;
    Ride(0);
    Target(State.Pins[0].At,State.Pins[0].Name);
    Notify(TEXT("БАМ  /  Дунайська, 45"));
}
