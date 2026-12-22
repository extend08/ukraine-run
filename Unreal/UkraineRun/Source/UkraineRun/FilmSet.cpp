#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "Dom/JsonObject.h"
#include "ArcadeFX.h"
#include "CityAudio.h"
#include "StreetRadio.h"
#include "Components/BoxComponent.h"

namespace DniproStudio
{
FVector2D Front(const FFrontage& Shop)
{
    return {Shop.Center.X,Shop.Center.Y>1696.?Shop.Base.Min.Y:Shop.Base.Max.Y};
}

void StageProp(FFrontage& Shop,bool On)
{
    const FVector2D Face=Front(Shop);
    const double Side=Face.Y>1696.?-1.:1.;
    const FVector Origin=DniproSpace::Location(Face.X-2.,Face.Y+Side*1.76,.115);
    const FVector Offsets[]={{0,0,121},{0,0,166},{0,-25,112},{0,25,112},{0,-10,45},{0,10,45}};
    const double T=FMath::Max(0.,Shop.Age-.045);
    for (int32 I=0;I<Shop.Mannequin.Num();++I)
    {
        auto* Part=Shop.Mannequin[I];
        if (On!=Part->IsVisible()) Part->SetVisibility(On);
        if (!On) continue;
        const auto& Offset=Offsets[I];
        const double A=I*2.399+Face.X;
        const double V=143.+80.*std::cos(A+2.);
        const double Rest=I==0?16.:I==1?11.:8.;
        const double Land=(V+std::sqrt(V*V+1960.*(Offset.Z-Rest)))/980.;
        const double U=FMath::Min(T,Land);
        const double After=FMath::Max(0.,T-Land);
        const double Bounce=FMath::Max(0.,After*(91.-490.*After));
        const double D=U+.11*(1.-std::exp(-6.*After));
        const FVector Travel(Side*D*(208.+101.*std::cos(A)),D*std::sin(A)*232.,V*U-490.*U*U+Bounce);
        const FRotator Spin((I%2?-90.:90.)*U/Land,Side<0?180.+D*178.:D*135.,0.);
        Part->SetWorldLocationAndRotation(Origin+Offset+Travel,Spin);
    }
}
}

bool ADniproPawn::OccupiedSet(double X,double Y,double Radius,bool Camera) const
{
    if (!State.Studio) return false;
    if (!Camera && (X<813.5+Radius || X>914.-Radius || FMath::Abs(Y-1696.)>27.-Radius)) return true;
    for (const auto& Shop:Frontages)
    {
        if (Camera && Shop.Age>1.8) continue;
        if (Shop.Base.ComputeSquaredDistanceToPoint(FVector2D(X,Y))<Radius*Radius) return true;
        if (Shop.Age>1. && !Camera)
        {
            const auto P=DniproSpace::Location(X,Y);
            for (const auto& C:Shop.Pieces)
            {
                if (!C.Released || C.Mesh->Bounds.Origin.Z<33.) continue;
                const auto Box=C.Mesh->Bounds.GetBox();
                if (Box.Min.Z<96. && Box.Max.Z>55. && Box.ExpandBy(Radius*82.).IsInsideXY(P)) return true;
            }
        }
    }
    return false;
}

void ADniproPawn::Studio(bool Open)
{
    if (State.JobIndex>=0 || State.TourIndex>=0)
    {
        Notify(TEXT("Спершу заверши коло або доставку"));
        return;
    }
    if (Open && !State.Town.FilmSet)
    {
        Notify(TEXT("Знімальний майданчик є лише на БАМі"));
        return;
    }
    if (Open && !Scenery)
    {
        const auto Scene=DniproSpace::Read(TEXT("Models/Arcade/scene.json"));
        if (!Scene) return;
        const auto& Spawn=Scene->GetArrayField(TEXT("start"));
        StudioStart={Spawn[0]->AsNumber(),Spawn[1]->AsNumber()};
        StudioHeading=Dnipro::mapYaw(Spawn[2]->AsNumber());
        Scenery=City->Model(Scene->GetStringField(TEXT("props")));
        if (!Scenery) return;
        // The district surface is visual only. Give Chaos a floor at the
        // pavement level of the set, independent of the driving map.
        StudioFloor=NewObject<UBoxComponent>(City,NAME_None,RF_Transient);
        StudioFloor->SetWorldLocation(DniproSpace::Location(852.,1696.,-.425));
        StudioFloor->InitBoxExtent(FVector(6500,8300,50));
        StudioFloor->SetCanEverAffectNavigation(false);
        StudioFloor->SetGenerateOverlapEvents(false);
        StudioFloor->SetCollisionObjectType(ECC_WorldStatic);
        StudioFloor->SetCollisionResponseToAllChannels(ECR_Ignore);
        StudioFloor->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
        StudioFloor->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        StudioFloor->RegisterComponent();
        for (const auto& Entry:Scene->GetArrayField(TEXT("buildings")))
        {
            const auto& Data=Entry->AsObject();
            FFrontage Shop;
            Shop.Whole=City->Model(Data->GetStringField(TEXT("file")));
            if (!Shop.Whole) continue;
            Shop.SplitFile=Data->GetStringField(TEXT("file"));
            Shop.SplitFile.RemoveFromEnd(TEXT(".dmesh"));
            Shop.SplitFile+=TEXT("_cut");
            Shop.Center={Data->GetNumberField(TEXT("x")),Data->GetNumberField(TEXT("y"))};
            Shop.Height=Data->GetNumberField(TEXT("height"));
            for (const auto& P:Data->GetArrayField(TEXT("footprint")))
            {
                const auto& Pair=P->AsArray();
                Shop.Base+=FVector2D(Pair[0]->AsNumber(),Pair[1]->AsNumber());
            }
            TArray<FVector> Pivots;
            Pivots.Init(FVector::ZeroVector,6);
            Shop.Mannequin=City->Articulate(TEXT("Models/Arcade/dummy.dmesh"),Pivots);
            Frontages.Add(MoveTemp(Shop));
        }
    }
    if (!Scenery) return;
    if (Open && !State.Studio)
    {
        SavedSeat=Active;
        SavedBike=Vehicles[0];
        ReturnSim=State.Sim;
        if (Active>0) Vehicles[Active].Body->SetVisibility(true);
    }
    State.Studio=Open;
    State.Collapsed=0;
    Shake=0;
    Effects->ResetSetEffects();
    StudioFloor->SetCollisionEnabled(Open?ECollisionEnabled::PhysicsOnly:ECollisionEnabled::NoCollision);
    Scenery->SetVisibility(Open);
    for (auto& Shop:Frontages)
    {
        for (auto& C:Shop.Pieces)
        {
            if (C.Released) C.Mesh->SetSimulatePhysics(false);
            C.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            C.Mesh->SetVisibility(false);
            C.Mesh->SetWorldLocationAndRotation(C.Pivot,FQuat::Identity,false,nullptr,ETeleportType::ResetPhysics);
            C.Released=C.Sounded=false;
            C.PreviousDown=0;
        }
        Shop.Whole->SetVisibility(Open);
        Shop.GlassTimer=Shop.DustTimer=0;
        Shop.Age=-1.;
        DniproStudio::StageProp(Shop,Open);
    }
    if (Open)
    {
        State.Sim.mode=0;
        State.Sim.zoom=1;
        Vehicles[0].Position=StudioStart;
        Vehicles[0].Heading=StudioHeading;
        Ride(0);
        Notify(TEXT("Кіномайданчик   •   K — обвал декорації"),3.3f);
    }
    else
    {
        Vehicles[0]=SavedBike;
        Active=SavedSeat;
        State.VehicleName=Active<0?TEXT("Пішки"):Vehicles[Active].Name;
        const auto Current=State.Sim;
        State.Sim=ReturnSim;
        State.Sim.steering=Current.steering;
        State.Sim.sensitivity=Current.sensitivity;
        State.Sim.follow=Current.follow;
        State.Sim.autoCenter=Current.autoCenter;
        Sync(true,0);
        Notify(TEXT("Повернення в район"));
    }
}

void ADniproPawn::Collapse()
{
    if (!State.Studio) return;
    const FVector2D Here(State.Sim.x,State.Sim.y);
    const FVector2D Facing(std::sin(State.Sim.eye),std::cos(State.Sim.eye));
    FFrontage* Choice=nullptr;
    double Best=1.e8;
    for (auto& Shop:Frontages)
    {
        if (Shop.Age>=0.) continue;
        const auto D=DniproStudio::Front(Shop)-Here;
        const double Score=D.Size()+33.*(1.-FVector2D::DotProduct(D.GetSafeNormal(),Facing));
        if (Score<Best) {Choice=&Shop; Best=Score;}
    }
    if (!Choice) { Notify(TEXT("R — відновити всі декорації")); return; }
    if (Choice->Pieces.IsEmpty() && !City->LoadBreakables(Choice->SplitFile,Choice->Pieces))
    {
        UE_LOG(LogTemp,Error,TEXT("Could not load %s"),*Choice->SplitFile);
        return;
    }
    Choice->Age=0;
    const double Sign=Choice->Center.Y>1696.?-1.:1.;
    const auto Storefront=DniproStudio::Front(*Choice);
    const FVector Datum=DniproSpace::Location(Storefront.X,Storefront.Y);
    FRandomStream Random(FMath::RoundToInt(Choice->Center.X*100.)+State.Collapsed*187);
    const double Lean=Random.FRand()>.5f?1.:-1.;
    const double Bias=Lean*Random.FRandRange(35.f,181.f);
    for (auto& C:Choice->Pieces)
    {
        const auto Offset=C.Pivot-Datum;
        const double Edge=(Offset.Y-Bias)/480.;
        const double Depth=FMath::Abs(Offset.X)/700.;
        const bool Panel=C.Kind==TEXT("front"), Deck=C.Kind==TEXT("deck"), Label=C.Kind==TEXT("sign");
        const bool Back=C.Kind==TEXT("back");
        C.Delay=FMath::Max(0.,(Panel?.025:Label?.045:Deck?.27:.12)+.19*Depth+
            .16*FMath::Abs(Edge)+.00027*Offset.Z+Random.FRandRange(-.075f,.12f));
        const double Lateral=FMath::Clamp(Edge,-1.,1.);
        const double Push=Label?280.:Panel?Random.FRandRange(145.f,324.f):
            Back?-Random.FRandRange(63.f,175.f):Deck?Random.FRandRange(-56.f,89.f):Random.FRandRange(-78.f,103.f);
        C.Kick=FVector(Sign*Push,Lateral*(Deck?47.:127.)+Random.FRandRange(-67.f,67.f),
            Random.FRandRange(18.f,Deck?61.f:178.f));
        C.Spin=FVector(Random.FRandRange(-85.f,85.f),Sign*(Panel?Random.FRandRange(71.f,177.f):
            Random.FRandRange(-89.f,67.f)),Random.FRandRange(-61.f,61.f));
        if (Deck)
        {
            C.Kick.Y+=Lean*56.;
            C.Spin.X=Lean*Random.FRandRange(28.f,78.f);
        }
        C.Mesh->SetVisibility(true);
        C.Mesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    }
    // All exterior pieces start in the model's original positions. Neither
    // the source building nor the debris is moved below the ground plane.
    Choice->Whole->SetVisibility(false);
    ++State.Collapsed;
    const FVector2D Front=DniproStudio::Front(*Choice);
    const auto Pos=DniproSpace::Location(Front.X,Front.Y+(Front.Y>1696.?-1.75:1.75),.85);
    Radio->Duck();
    CityAudio->CollapseAudio(Pos,float(FMath::Clamp(Choice->Height*.09,.42,1.)));
    Effects->Burst(Pos,Choice->Height>6.?1.34f:1.02f);
    Shake=FMath::Clamp(14./(Front-Here).Size(),.1,1.);
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_STUDIO collapse=%d"),State.Collapsed);
}

void ADniproPawn::AnimateSet(double Dt)
{
    if (!State.Studio) return;
    Shake=FMath::Max(0.,Shake-Dt*1.67);
    for (auto& Shop:Frontages)
    {
        if (Shop.Age<0. || Shop.Age>8.) continue;
        Shop.Age+=Dt;
        Shop.DustTimer-=Dt;
        Shop.GlassTimer-=Dt;
        if (Shop.Age<2.) DniproStudio::StageProp(Shop,true);
        const double Sign=Shop.Center.Y>1696.?-1.:1.;
        for (auto& C:Shop.Pieces)
        {
            if (C.Anchored || Shop.Age<C.Delay) continue;
            auto* Mesh=C.Mesh;
            if (!C.Released)
            {
                C.Released=true;
                Mesh->SetSimulatePhysics(true);
                Mesh->SetPhysicsLinearVelocity(C.Kick);
                Mesh->SetPhysicsAngularVelocityInDegrees(C.Spin);
                if (C.Glass && Shop.GlassTimer<=0)
                {
                    const double Direction=C.Kind==TEXT("back")?-Sign:Sign;
                    Effects->BreakGlass(C.Pivot+FVector(Direction*25.,0.,0.),114.f,FVector(Direction,0.,0.));
                    Shop.GlassTimer=.034f;
                }
            }
            else if (!C.Sounded)
            {
                const auto Velocity=Mesh->GetPhysicsLinearVelocity();
                const double Down=-Velocity.Z;
                const FVector At=Mesh->GetComponentLocation();
                // Dynamic impacts can happen above ground on top of an
                // earlier fragment. Use loss of downward speed, not a timer.
                if (C.PreviousDown>133. && Down<C.PreviousDown*.55)
                {
                    C.Sounded=true;
                    const float Size=float(FMath::Clamp(.26*C.Area+.00054*C.PreviousDown,.12,1.));
                    if (Shop.DustTimer<=0)
                    {
                        const FVector Point(At.X,At.Y,FMath::Max(10.,At.Z-Mesh->Bounds.BoxExtent.Z*.74));
                        CityAudio->DebrisAudio(Point,Size);
                        Effects->RubbleImpact(Point,Size);
                        Shop.DustTimer=.052f;
                        Shake=FMath::Max(Shake,.13*Size);
                    }
                }
                C.PreviousDown=Down;
            }
        }
    }
}
