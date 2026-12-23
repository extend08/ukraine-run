#include "StreetLife.h"
#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "HeroAnim.h"
#include "Animation/AnimSequenceBase.h"
#include "AnimationRuntime.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Dom/JsonObject.h"
#include "Dom/JsonValue.h"
#include "Misc/Paths.h"

namespace StreetLife
{
FVector2D Closest(const FDniproStreet& Lane,const FVector2D& Point)
{
    return Lane.A+Lane.Axis*FMath::Clamp(FVector2D::DotProduct(Point-Lane.A,Lane.Axis),0.,Lane.Length);
}

// Idle, walk and run loops of MetaHuman Creator (Tools/mh_gaits.py) and a
// fall from the UE mannequin set (Tools/mh_anims.py marks it compatible).
static TArray<UAnimSequenceBase*> Gaits;
// The district, for the height of the ground under each walker.
static const ADniproDistrict* Terrain=nullptr;
// Clips of the procedural animator (HeroAnim.h), and the hero's eyes, which
// passers-by glance at when he comes close.
static FDniproClips Clips;
static FVector HeroEye=FVector::ZeroVector;
// Everyone on the street, so that people standing together face each other.
static const TArray<FNeighbour>* Crowd=nullptr;
// Ground speed of the walk and run loops in m/s, for the play rate.
constexpr double WalkSpeed=1.87,JogSpeed=4.68;

void Show(FNeighbour& N,bool Visible)
{
    N.Active=Visible;
    // Hiding a mesh would build its buffers anew each time, up to half a million
    // vertices. A jointed body that is away waits deep underground instead.
    for (auto* Mesh:N.Parts)
    {
        Mesh->SetVisibility(!N.Avatar);
        if (!Visible && !N.Avatar) Mesh->SetWorldLocation(FVector(0.,0.,-1.e6));
    }
    if (N.Avatar) N.Avatar->SetActorHiddenInGame(!Visible);
    for (auto* Shoe:N.Shoes) Shoe->SetVisibility(Visible);
}

// The Game Animation Sample clips and their strides (DniproData/gaits.json,
// measured by Tools/gasp_retarget.py): Style 0 "N" (Neutral), 1 "R" (Relaxed).
void LoadStrides(FDniproClips& C,const TFunctionRef<UAnimSequenceBase*(const TCHAR*)>& Clip)
{
    if (!FPaths::FileExists(DniproSpace::Path(TEXT("gaits.json")))) return;
    const TSharedPtr<FJsonObject> Data=DniproSpace::Read(TEXT("gaits.json"));
    if (!Data) return;
    auto Fill=[&](const FString& Name,FDniproStride& S)
    {
        const TSharedPtr<FJsonObject>* Entry=nullptr;
        if (!Data->TryGetObjectField(Name,Entry) || !Entry) return;
        S.Clip=Clip(*FString::Printf(TEXT("GASP/MH/MH_%s.MH_%s"),*Name,*Name));
        S.Speed=(*Entry)->GetNumberField(TEXT("speed"));
        S.Turn=(*Entry)->GetNumberField(TEXT("turn"));
        auto Table=[&](const TCHAR* Field,TArray<FVector2D>& Into)
        {
            const TArray<TSharedPtr<FJsonValue>>* Rows=nullptr;
            if (!(*Entry)->TryGetArrayField(Field,Rows) || !Rows) return;
            for (const auto& Row:*Rows)
            {
                const auto& Pair=Row->AsArray();
                if (Pair.Num()>=2) Into.Add(FVector2D(Pair[0]->AsNumber(),Pair[1]->AsNumber()));
            }
        };
        Table(TEXT("knots"),S.Knots);
        Table(TEXT("path"),S.Path);
        Table(TEXT("yaw"),S.Yaw);
    };
    const TCHAR* Tags[2]={TEXT("N"),TEXT("R")};
    const TCHAR* Ways[4]={TEXT("F"),TEXT("R"),TEXT("B"),TEXT("L")};
    const TCHAR* Gears[3]={TEXT("Walk"),TEXT("Jog"),TEXT("Sprint")};
    int32 Loaded=0;
    for (int32 Style=0;Style<2;++Style)
    {
        auto& Set=C.Styles[Style];
        const FString Tag=Tags[Style];
        for (int32 D=0;D<4;++D)
        {
            Fill(Tag+TEXT("_Walk_")+Ways[D],Set.Walks[D]);
            Fill(Tag+TEXT("_Jog_")+Ways[D],Set.Jogs[D]);
        }
        Fill(Tag+TEXT("_Sprint"),Set.Sprint);
        for (int32 G=0;G<3;++G)
        {
            Fill(Tag+TEXT("_")+Gears[G]+TEXT("Start"),Set.Starts[G]);
            Fill(Tag+TEXT("_")+Gears[G]+TEXT("Stop_L"),Set.Stops[G][0]);
            Fill(Tag+TEXT("_")+Gears[G]+TEXT("Stop_R"),Set.Stops[G][1]);
        }
        Fill(Tag+TEXT("_TurnL"),Set.TurnLeft);
        Fill(Tag+TEXT("_TurnR"),Set.TurnRight);
        Set.Idle=Clip(*FString::Printf(TEXT("GASP/MH/MH_%s_Idle.MH_%s_Idle"),*Tag,*Tag));
        for (int32 I=1;I<=8;++I)
            if (auto* Fidget=Clip(*FString::Printf(TEXT("GASP/MH/MH_%s_Break%d.MH_%s_Break%d"),*Tag,I,*Tag,I)))
                Set.Breaks.Add(Fidget);
        Loaded+=Set.Valid()?1:0;
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_STRIDES styles=%d walk=%.2f jog=%.2f sprint=%.2f"),Loaded,
           C.Styles[0].WalkSpeed(),C.Styles[0].JogSpeed(),C.Styles[0].SprintSpeed());
}

// Put the MetaHuman where the jointed body is and pick its clip. The jointed
// body is still posed, hidden: collisions and the checks read it.
void Drive(FNeighbour& N,const FVector& Ground,double Stride,double Down)
{
    if (!N.Avatar || !N.Body || N.Dead) return;
    N.Avatar->SetActorLocationAndRotation(Ground,FRotator(0,FMath::RadiansToDegrees(N.Heading)-90.-N.BodyYaw,0));
    if (auto* Anim=Cast<UDniproHeroAnim>(N.Body->GetAnimInstance()))
    {
        auto& G=Anim->Gait;
        G.Speed=float(N.Pace*(1.-Down));
        // Walking on, or letting the pace die away (Advance eases it at rate 10).
        G.Want=float(N.Stride>.5?FMath::Max(N.Pace,.8):0.);
        G.Brake=10.f;
        G.Style=std::fmod(N.Rate*7.,1.)<.22?0:1;
        G.Down=Down>.3;
        G.Attack=float(N.Swing);
        G.Move=N.Moves%2;
        G.Hit=float(N.Hit);
        G.HitHead=N.HitHead;
        G.Crouch=N.Mood==3;
        G.Rate=float(.85+.3*std::fmod(N.Rate*7.,1.));
        // Glance at the hero when he is close, ahead of them and not a blur.
        const FVector2D Eye(HeroEye.X,HeroEye.Y);
        const FVector2D Me(Ground.X,Ground.Y);
        const double Near=(Eye-Me).Size()*.01;
        G.Look=!HeroEye.IsZero() && Near>.8 && Near<7.5 && N.Pace<2.5 && Down<.1;
        G.LookAt=HeroEye;
        if (!G.Look && N.Pace<.3 && Down<.1 && Crowd)
        {
            // Two people stopped close together talk: each turns to the other.
            double Best=3.6;
            for (const auto& O:*Crowd)
            {
                if (&O==&N || !O.Active || O.Species || !O.Avatar) continue;
                const double D=(O.At-N.At).Size();
                if (D<Best && D>.4) { Best=D; G.LookAt=DniproSpace::Location(O.At.X,O.At.Y,1.55)+FVector(0,0,Ground.Z); G.Look=true; }
            }
            G.Talk=G.Look;
        }
        else G.Talk=false;
        return;
    }
    const int32 Want=Down>.3?3:Stride<.3?0:N.Run>.5?2:1;
    if (Want!=N.Clip && Gaits.IsValidIndex(Want) && Gaits[Want])
    {
        N.Body->PlayAnimation(Gaits[Want],Want!=3);
        if (Want<3) N.Body->SetPosition(float(std::fmod(N.Rate*37.,1.)*Gaits[Want]->GetPlayLength()),false);
        N.Clip=Want;
    }
    const double Speed=N.Rate*(N.Run>.5?2.47:1.);
    N.Body->SetPlayRate(float(Want==1?FMath::Clamp(Speed/WalkSpeed,.55,1.3):
                              Want==2?FMath::Clamp(Speed/JogSpeed,.55,1.2):1.));
}

double Ease(double Value)
{
    const double T=FMath::Clamp(Value,0.,1.);
    return T*T*(3.-2.*T);
}


// Two-link solve in the sagittal plane. The forelegs and hindlegs of the
// pets bend in opposite directions, and each has a different bind pose.
void Leg(const FVector& Upper,const FVector& Lower,const FVector& Target,double Bend,
         FQuat& Thigh,FQuat& Calf)
{
    auto Angle=[](const FVector& V){return std::atan2(V.X,-V.Z);};
    auto Length=[](const FVector& V){return std::hypot(V.X,V.Z);};
    const double A=Length(Upper),B=Length(Lower);
    const double D=FMath::Clamp(Length(Target),std::abs(A-B)+.01,A+B-.001);
    auto Arc=[D](double U,double V){
        return std::acos(FMath::Clamp((U*U+D*D-V*V)/(2.*U*D),-1.,1.));
    };
    const double Aim=Angle(Target);
    Thigh=FRotator(FMath::RadiansToDegrees(Aim+Bend*Arc(A,B)-Angle(Upper)),0,0).Quaternion();
    Calf=FRotator(FMath::RadiansToDegrees(Aim-Bend*Arc(B,A)-Angle(Lower)),0,0).Quaternion();
}

struct FStep
{
    double X,Lift,Swing;
};

FStep StepAt(double Phase,double Run,double Stride,double Span,double Height)
{
    // During stance the foot moves at constant ground speed. During swing it
    // passes the supporting ankle with the heel raised, then plants flat.
    const double Cycle=Phase/(2.*UE_DOUBLE_PI);
    const double U=Cycle-std::floor(Cycle);
    const double Contact=.525-.208*Run;
    const double Swing=FMath::Clamp((U-Contact)/(1.-Contact),0.,1.);
    const double X=U<Contact?.5-U/Contact:Ease(Swing)-.5;
    const double Lift=std::sin(UE_DOUBLE_PI*Swing);
    return {Span*Contact*X*Stride,Height*Lift*Lift*Stride,Swing};
}

double CycleLength(const FNeighbour& N)
{
    const double Walk=N.Species==0?129.:N.Species==1?73.:40.;
    const double Run=N.Species==0?235.:N.Species==1?111.:59.;
    return FMath::Lerp(Walk,Run,N.Run);
}

void Advance(FNeighbour& N,double Travel,double TargetRun,double Dt)
{
    if (Dt>0.) N.Pace+=(Travel/Dt-N.Pace)*(1.-std::exp(-Dt*10.));
    N.Stride+=(double(Travel>0.)-N.Stride)*(1.-std::exp(-Dt*15.));
    N.Run+=(TargetRun-N.Run)*(1.-std::exp(-Dt*8.7));
    N.Phase=std::fmod(N.Phase+Travel*200.*UE_DOUBLE_PI/(CycleLength(N)*N.Scale),2.*UE_DOUBLE_PI);
}

void Pose(FNeighbour& N,double Time)
{
    const double Down=Ease((FallTime-N.Stumble)/.46)*Ease(N.Stumble/.97);
    const double Stride=N.Stride*(1.-Down);
    const double Run=N.Run*Stride;
    const double Sway=std::sin(N.Phase)*Stride;
    const double Chest=std::sin(Time*2.74+N.Rate*40.);
    const double Roll=Down*N.Lean*88.;
    const double Pitch=std::sin(Down*UE_DOUBLE_PI)*8.;
    const FQuat Turn=FRotator(0,FMath::RadiansToDegrees(N.Heading),0).Quaternion();
    const FQuat Tilt=FRotator(Pitch,0,Roll).Quaternion();
    FVector Ground=DniproSpace::Location(N.At.X,N.At.Y,N.Species==0?.109:.106);
    if (Terrain) Ground.Z+=Terrain->GroundAt(FVector2D(Ground.X,Ground.Y));
    const double Halo=N.Species==0?28.:N.Species==1?13.:7.;
    const double Pelvis=N.Species==0?91.:N.Species==1?44.:23.;
    const FVector Base=Ground+FVector(0,0,N.Scale*(Pelvis*std::cos(FMath::DegreesToRadians(Roll))+
                                           Halo*std::abs(std::sin(FMath::DegreesToRadians(Roll)))));
    if (!N.Species) Drive(N,Ground,Stride,Down);
    auto Set=[&](int32 Index,const FVector& Pivot,const FQuat& Rotation)
    {
        const FVector Position=Base+Turn.RotateVector(Tilt.RotateVector(Pivot-FVector(0.,0.,Pelvis)))*N.Scale;
        N.Parts[Index]->SetWorldLocationAndRotation(Position,Turn*Tilt*Rotation);
    };

    const auto& P=N.Pivots;
    if (!N.Species)
    {
        FStep Legs[2];
        double Height=90.25-.21*Chest-Stride*(2.86+Run*1.9+1.54*std::cos(2.*N.Phase));
        for (int32 J=0;J<2;++J)
        {
            Legs[J]=StepAt(N.Phase+J*UE_DOUBLE_PI,N.Run,Stride,CycleLength(N),11.+23.*Run);
            // Both ankles must be reachable without stretching the leg.
            const double X=Legs[J].X;
            Height=FMath::Min(Height,8.+Legs[J].Lift+std::sqrt(82.94*82.94-X*X));
        }
        Height-=Down*8.;
        const FVector Root(0,1.05*Sway,Height);
        const FQuat Torso=FRotator(-1.7-9.*Run-17.*Down+.54*Chest,
                            -5.1*Stride*std::cos(N.Phase-.07),1.18*Sway).Quaternion();
        Set(0,Root,Torso);
        const FQuat Head=Torso*FRotator(6.2*Run+.95*Chest-12.*Down,
                          (1.-Run)*8.*std::sin(Time*.81+N.Rate*34.)-3.8*Sway,-.75*Sway).Quaternion();
        const FVector Neck=Root+Torso.RotateVector(P[1]-P[0]);
        Set(1,Neck,Head);
        // The hair cap shares the head pose. Small delayed motion at the
        // crown keeps the hairline attached while the longer tips swing.
        const FQuat Hair=Head*FRotator((.33+Run*.93)*std::cos(N.Phase*2.-.7)*Stride,
                               Sway*(.52+Run*1.18),.19*Chest).Quaternion();
        Set(12,Neck+Head.RotateVector(P[12]-P[1]),Hair);
        for (int32 J=0;J<2;++J)
        {
            const int32 Upper=2+J,Lower=6+J,Hip=4+J,Knee=8+J,Foot=10+J;
            const double Side=J==0?-1.:1.;
            const double Pump=Side*std::cos(N.Phase-.19)*Stride;
            const double Relaxed=std::sin(Time*1.37+Side*1.21)*(1.-Stride);
            const auto Arm=Torso*FRotator(Pump*(18.+15.*Run)-14.*Run+12.*Down-3.5+Relaxed,
                                     -Side*Run*6.,Side*(-1.8+Run*1.5+10.*Down)).Quaternion();
            const FVector Shoulder=Root+Torso.RotateVector(P[Upper]-P[0]);
            Set(Upper,Shoulder,Arm);
            const FQuat Fore=Arm*FRotator(10.+8.*Stride+54.*Run+9.*Pump+33.*Down-.8*Relaxed,
                                         -Side*(5.+11.*Run),0).Quaternion();
            Set(Lower,Shoulder+Arm.RotateVector(P[Lower]-P[Upper]),Fore);

            const auto& Step=Legs[J];
            FVector Socket=Root+(P[Hip]-P[0]);
            const FVector Target(Step.X-31.*Down,0,8.+Step.Lift+20.*Down-Height);
            FQuat A,B;
            Leg(P[Knee]-P[Hip],P[Foot]-P[Knee],Target,1.,A,B);
            Set(Hip,Socket,A);
            const FVector Joint=Socket+A.RotateVector(P[Knee]-P[Hip]);
            Set(Knee,Joint,B);
            const double Flex=Stride*std::sin(2.*UE_DOUBLE_PI*Step.Swing);
            const double Angle=-(Flex>0?15.+27.*Run:7.)*Flex*std::sin(UE_DOUBLE_PI*Step.Swing);
            Set(Foot,Joint+B.RotateVector(P[Foot]-P[Knee]),FRotator(Angle,Side*3.,0.).Quaternion());
        }
        return;
    }

    const bool Dog=N.Species==1;
    const double Size=Dog?1.:.53;
    const double Bob=Size*(.18*Chest-Stride*(2.4+2.5*std::cos(2.*N.Phase))-.65-Down*1.6);
    const FVector Lift(0,0,Bob);
    Set(0,Lift,FQuat::Identity);
    Set(1,P[1]+Lift,FRotator(Chest*3.-(N.Rest>0?20.:0.)-7.*Run,
                              13.*std::sin(Time*1.66+N.Rate*20.),.8*Sway).Quaternion());
    Set(6,P[6]+Lift,FRotator(5.*Chest,(Dog?31.:16.)*std::sin(Time*(Dog?6.2:2.7)),0).Quaternion());
    for (int32 J=0;J<4;++J)
    {
        const bool Front=J<2;
        const int32 Upper=2+J,Lower=7+J;
        const double Phase=N.Phase+(J%2)*UE_DOUBLE_PI+(Front?0.:UE_DOUBLE_PI-.39*(1.-Run));
        const auto Step=StepAt(Phase,N.Run,Stride,CycleLength(N),Size*(7.+6.*Run));
        const FVector Socket=P[Upper]+Lift;
        const FVector Paw(P[Upper].X,P[Lower].Y,Size*3.6);
        const FVector Target=Paw+FVector(Step.X-5.*Down,0,Step.Lift+4.*Down)-Socket;
        FQuat A,B;
        Leg(P[Lower]-P[Upper],Paw-P[Lower],Target,Front?-1.:1.,A,B);
        Set(Upper,Socket,A);
        Set(Lower,Socket+A.RotateVector(P[Lower]-P[Upper]),B);
    }
}
}

void FNeighbour::Frame(FNeighbour& N,FVector2D Point,double Facing,double Cycle,double Running,double Seconds)
{
    if (N.Parts.IsEmpty()) return;
    N.At=Point;
    N.Heading=Facing;
    N.Phase=Cycle;
    N.Stride=Running<0.?0.:1.;
    N.Run=FMath::Clamp(Running,0.,1.);
    N.Rest=0.;
    StreetLife::Show(N,true);
    StreetLife::Pose(N,Seconds);
}

bool ADniproPawn::PreparePeople()
{
    const TArray<FVector> Human={{0,0,91},{0,0,153},{0,-17.4,142},{0,17.4,142},{0,-9,91},{0,9,91},
                               {-2.9,-22.8,114},{-2.9,22.8,114},{0,-9,48},{0,9,48},{0,-9,8},{0,9,8},{0,0,168}};
    const TArray<FVector> Dog={{0,0,0},{25,0,51},{22,-8,44},{22,8,44},{-22,-8,44},{-22,8,44},{-31,0,50},
                              {19.65,-8.53,26},{19.65,8.53,26},{-17,-8.53,29},{-17,8.53,29}};
    const TArray<FVector> Cat={{0,0,0},{14,0,26},{12,-4.5,23},{12,4.5,23},{-12,-4.5,23},{-12,4.5,23},{-17,0,26},
                              {10.43,-4.46,14.82},{10.43,4.46,14.82},{-8.77,-4.46,15.44},{-8.77,4.46,15.44}};
    for (int32 I=0;I<22;++I)
    {
        auto& N=Neighbours.AddDefaulted_GetRef();
        N.Species=I%5==1?1:I%5==3?2:0;
        N.Pivots=N.Species==0?Human:N.Species==1?Dog:Cat;
        const int32 Style=I%(N.Species==0?8:2);
        const TCHAR* Kind=N.Species==0?TEXT("adult"):N.Species==1?TEXT("dog"):TEXT("cat");
        N.Parts=City->Articulate(FString::Printf(TEXT("Models/Locals/%s%d.dmesh"),Kind,Style),N.Pivots);
        if (N.Parts.Num()!=N.Pivots.Num()) return false;
        N.Scale=(N.Species==0?.965-.056*(Style%2):.87)+.012*((I*7)%11);
        for (auto* Part:N.Parts) Part->SetWorldScale3D(FVector(N.Scale));
    }
    // MetaHuman passers-by (Tools/mh_cast.py), when they have been built.
    // Their garment has no shoes: each wears a pair from tools/unreal/shoes.py.
    static const TCHAR* Faces[][2]={{TEXT("Petrovych"),TEXT("shoe_brown")},{TEXT("Olena"),TEXT("sandal_light")},
        {TEXT("Halyna"),TEXT("flat_black")},{TEXT("Vova"),TEXT("sneaker_dark")},
        {TEXT("Natasha"),TEXT("sandal_light")},{TEXT("Mykola"),TEXT("shoe_brown")},{TEXT("Tania"),TEXT("flat_black")},
        {TEXT("Dimon"),TEXT("sneaker_white")},{TEXT("Ira"),TEXT("sneaker_white")}};
    TArray<UClass*> People;
    TArray<FString> Styles;
    for (const auto& Face:Faces)
        if (auto* Class=LoadClass<AActor>(nullptr,*FString::Printf(TEXT("/Game/MetaHumans/%s/BP_%s.BP_%s_C"),Face[0],Face[0],Face[0]),
                                          nullptr,LOAD_Quiet|LOAD_NoWarn))
        {
            People.Add(Class);
            Styles.Add(Face[1]);
        }
    // Fit a pair to the bind pose: the heel part rides the foot bone, the toe
    // box the ball bone, scaled from the canonical foot of shoes.py.
    auto Wear=[this](FNeighbour& N,const FString& Style)
    {
        const auto* Asset=N.Body->GetSkinnedAsset();
        if (!Asset) return;
        const FReferenceSkeleton& Ref=Asset->GetRefSkeleton();
        for (const TCHAR* Side:{TEXT("l"),TEXT("r")})
        {
            const int32 Foot=Ref.FindBoneIndex(*FString::Printf(TEXT("foot_%s"),Side));
            const int32 Ball=Ref.FindBoneIndex(*FString::Printf(TEXT("ball_%s"),Side));
            if (Foot==INDEX_NONE || Ball==INDEX_NONE) continue;
            const FTransform F=FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref,Foot);
            const FTransform B=FAnimationRuntime::GetComponentSpaceTransformRefPose(Ref,Ball);
            FVector Along=B.GetLocation()-F.GetLocation();
            const double Reach=FVector2D(Along.X,Along.Y).Size();
            Along.Z=0;
            if (Reach<5. || !Along.Normalize()) continue;
            const FQuat Axes=FRotationMatrix::MakeFromXZ(Along,FVector::UpVector).ToQuat();
            const double Long=Reach/14.,Wide=FMath::Clamp(Long,.9,1.1);
            auto Put=[&](const TCHAR* Part,int32 Bone,const FTransform& At,double Height)
            {
                auto* Mesh=City->Model(FString::Printf(TEXT("Models/Shoes/%s_%s.dmesh"),*Style,Part));
                if (!Mesh) return;
                FTransform Rel=FTransform(Axes,At.GetLocation()).GetRelativeTransform(At);
                Rel.SetScale3D(FVector(Long,Wide,FMath::Clamp(Height,.7,1.4)));
                Mesh->AttachToComponent(N.Body,FAttachmentTransformRules::KeepRelativeTransform,Ref.GetBoneName(Bone));
                Mesh->SetRelativeTransform(Rel);
                Mesh->SetVisibility(false);
                N.Shoes.Add(Mesh);
            };
            Put(TEXT("heel"),Foot,F,F.GetLocation().Z/8.5);
            Put(TEXT("toe"),Ball,B,B.GetLocation().Z/3.);
        }
    };
    // Left from the previous city when the level was opened again.
    StreetLife::Terrain=nullptr;
    StreetLife::Crowd=nullptr;
    StreetLife::HeroEye=FVector::ZeroVector;
    HeroClass=LoadClass<AActor>(nullptr,TEXT("/Game/MetaHumans/Sashko/BP_Sashko.BP_Sashko_C"),nullptr,LOAD_Quiet|LOAD_NoWarn);
    {
        auto Clip=[](const TCHAR* Path)->UAnimSequenceBase*
        {
            auto* Anim=LoadObject<UAnimSequenceBase>(nullptr,*(FString(TEXT("/Game/Characters/"))+Path),nullptr,LOAD_Quiet|LOAD_NoWarn);
            if (Anim) Anim->AddToRoot();
            return Anim;
        };
        auto& C=StreetLife::Clips;
        C.Idle=Clip(TEXT("MetaHuman/AS_MH_Neutral_Stand_Idle_Loop.AS_MH_Neutral_Stand_Idle_Loop"));
        C.Walk=Clip(TEXT("MetaHuman/AS_MH_Neutral_Walk_Loop_F.AS_MH_Neutral_Walk_Loop_F"));
        C.Run=Clip(TEXT("MetaHuman/AS_MH_Neutral_Run_Loop_F.AS_MH_Neutral_Run_Loop_F"));
        C.Jump=Clip(TEXT("Mannequins/Anims/Unarmed/Jump/MM_Jump.MM_Jump"));
        C.Fall=Clip(TEXT("Mannequins/Anims/Unarmed/Jump/MM_Fall_Loop.MM_Fall_Loop"));
        C.Land=Clip(TEXT("Mannequins/Anims/Unarmed/Jump/MM_Land.MM_Land"));
        C.Down=Clip(TEXT("Mannequins/Anims/Death/MM_Death_Front_01.MM_Death_Front_01"));
        // Quaternius Universal Animation Library (CC0), retargeted onto the
        // MetaHuman body by Tools/hero_retarget.py.
        C.Seat=Clip(TEXT("UAL/MH/MH_Driving_Loop.MH_Driving_Loop"));
        auto Ual=[&Clip](const TCHAR* Name){ return Clip(*FString::Printf(TEXT("UAL/MH/MH_%s.MH_%s"),Name,Name)); };
        C.Jab=Ual(TEXT("Punch_Jab"));
        C.Cross=Ual(TEXT("Punch_Cross"));
        C.PistolIdle=Ual(TEXT("Pistol_Idle_Loop"));
        C.AimMid=Ual(TEXT("Pistol_Aim_Neutral"));
        C.AimUp=Ual(TEXT("Pistol_Aim_Up"));
        C.AimDown=Ual(TEXT("Pistol_Aim_Down"));
        C.Shoot=Ual(TEXT("Pistol_Shoot"));
        C.Reload=Ual(TEXT("Pistol_Reload"));
        C.HitChest=Ual(TEXT("Hit_Chest"));
        C.HitHead=Ual(TEXT("Hit_Head"));
        C.Cower=Ual(TEXT("Crouch_Idle_Loop"));
        // The pistol from Epic's Lyra Starter Game when present (Tools/lyra_retarget.py):
        // held at the hip, raised to the sights, fired and reloaded. The chest
        // turns it onto the target (HeroAnim Aim), so one sights pose serves.
        auto Lyra=[&Clip](const TCHAR* Name){ return Clip(*FString::Printf(TEXT("Lyra/MH/MH_%s.MH_%s"),Name,Name)); };
        FString Pick=TEXT("aim,hip,fire,reload");
        FParse::Value(FCommandLine::Get(),TEXT("DniproLyra="),Pick);
        auto Use=[&Pick](const TCHAR* Part){ return Pick.Contains(Part); };
        if (auto* Sights=Use(TEXT("aim"))?Lyra(TEXT("PistolAim")):nullptr) C.AimMid=C.AimUp=C.AimDown=Sights;
        if (auto* Hip=Use(TEXT("hip"))?Lyra(TEXT("PistolHip")):nullptr) C.PistolIdle=Hip;
        if (auto* Fire=Use(TEXT("fire"))?Lyra(TEXT("PistolFire")):nullptr) C.Shoot=Fire;
        if (auto* Reload=Use(TEXT("reload"))?Lyra(TEXT("PistolReload")):nullptr) C.Reload=Reload;
        C.Talk=Ual(TEXT("Idle_Talking_Loop"));
        C.WalkSpeed=StreetLife::WalkSpeed;
        C.RunSpeed=StreetLife::JogSpeed;
        // Epic's Game Animation Sample, retargeted onto the MetaHuman skeleton
        // by Tools/gasp_retarget.py: the hero walks in its brisk "Neutral"
        // style, the passers-by mostly in its "Relaxed" one.
        StreetLife::LoadStrides(C,Clip);
        C.Bench=Clip(TEXT("GASP/MH/MH_Bench_Idle.MH_Bench_Idle"));
    }
    StreetLife::Gaits.Reset();
    for (const TCHAR* Clip:{TEXT("MetaHuman/AS_MH_Neutral_Stand_Idle_Loop.AS_MH_Neutral_Stand_Idle_Loop"),
                            TEXT("MetaHuman/AS_MH_Neutral_Walk_Loop_F.AS_MH_Neutral_Walk_Loop_F"),
                            TEXT("MetaHuman/AS_MH_Neutral_Run_Loop_F.AS_MH_Neutral_Run_Loop_F"),
                            TEXT("Mannequins/Anims/Death/MM_Death_Front_01.MM_Death_Front_01")})
    {
        auto* Anim=LoadObject<UAnimSequenceBase>(nullptr,*(FString(TEXT("/Game/Characters/"))+Clip),
                                                 nullptr,LOAD_Quiet|LOAD_NoWarn);
        if (Anim) Anim->AddToRoot();
        StreetLife::Gaits.Add(Anim);
    }
    const bool Gaited=!StreetLife::Gaits.Contains(nullptr);
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_PEOPLE metahumans=%d gaits=%d"),People.Num(),Gaited?4:0);
    int32 Next=0;
    for (auto& N:Neighbours)
    {
        if (N.Species || People.IsEmpty() || !Gaited) continue;
        FActorSpawnParameters Spawn;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        const int32 Who=Next++%People.Num();
        auto* Avatar=GetWorld()->SpawnActor<AActor>(People[Who],FTransform::Identity,Spawn);
        if (!Avatar) continue;
        Avatar->SetActorEnableCollision(false);
        Avatar->SetActorHiddenInGame(true);
        TArray<USkeletalMeshComponent*> Meshes;
        Avatar->GetComponents(Meshes);
        for (auto* Mesh:Meshes)
        {
            Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
            if (Mesh->GetName()==TEXT("Body")) N.Body=Mesh;
        }
        if (!N.Body) { Avatar->Destroy(); continue; }
        if (StreetLife::Clips.Valid())
        {
            N.Body->SetAnimInstanceClass(UDniproHeroAnim::StaticClass());
            if (auto* Anim=Cast<UDniproHeroAnim>(N.Body->GetAnimInstance())) Anim->Clips=&StreetLife::Clips;
        }
        else N.Body->SetAnimationMode(EAnimationMode::AnimationSingleNode);
        N.BodyYaw=N.Body->GetRelativeRotation().Yaw;
        N.BodyRelative=N.Body->GetRelativeTransform();
        N.Avatar=Avatar;
        Wear(N,Styles[Who]);
        for (auto* Part:N.Parts) Part->SetVisibility(false);
    }
    // Four more bodies for the benches near the hero (Sit).
    Sitters.Reset();
    for (int32 I=0;I<4 && StreetLife::Clips.Bench && !People.IsEmpty();++I)
    {
        FActorSpawnParameters Spawn;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        const int32 Who=(I*3+5)%People.Num();
        auto* Avatar=GetWorld()->SpawnActor<AActor>(People[Who],FTransform::Identity,Spawn);
        if (!Avatar) continue;
        Avatar->SetActorEnableCollision(false);
        Avatar->SetActorHiddenInGame(true);
        FNeighbour& N=Sitters.AddDefaulted_GetRef();
        TArray<USkeletalMeshComponent*> Meshes;
        Avatar->GetComponents(Meshes);
        for (auto* Mesh:Meshes)
        {
            Mesh->VisibilityBasedAnimTickOption=EVisibilityBasedAnimTickOption::OnlyTickPoseWhenRendered;
            if (Mesh->GetName()==TEXT("Body")) N.Body=Mesh;
        }
        if (!N.Body) { Avatar->Destroy(); Sitters.Pop(); continue; }
        N.Body->SetAnimInstanceClass(UDniproHeroAnim::StaticClass());
        if (auto* Anim=Cast<UDniproHeroAnim>(N.Body->GetAnimInstance())) Anim->Clips=&StreetLife::Clips;
        N.BodyYaw=N.Body->GetRelativeRotation().Yaw;
        N.Avatar=Avatar;
        N.Rate=.37+.21*I;
        Wear(N,Styles[Who]);
        StreetLife::Show(N,false);
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_SITTERS bodies=%d benches=%d clip=%d"),Sitters.Num(),City?City->Benches.Num():-1,
           StreetLife::Clips.Bench?1:0);
    if (!PrepareDrunks(Human)) return false;
    PlayerBody.Pivots=Human;
    PlayerBody.Parts=City->Articulate(TEXT("Models/Locals/adult4.dmesh"),Human);
    // The hero: Sashko on foot, on the scooter and at the wheel. The jointed
    // body stays underneath, hidden, for the collisions and the checks.
    if (HeroClass && StreetLife::Clips.Valid())
    {
        FActorSpawnParameters Spawn;
        Spawn.SpawnCollisionHandlingOverride=ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
        if (auto* Avatar=GetWorld()->SpawnActor<AActor>(HeroClass,FTransform::Identity,Spawn))
        {
            Avatar->SetActorEnableCollision(false);
            Avatar->SetActorHiddenInGame(true);
            TArray<USkeletalMeshComponent*> Meshes;
            Avatar->GetComponents(Meshes);
            for (auto* Mesh:Meshes) if (Mesh->GetName()==TEXT("Body")) PlayerBody.Body=Mesh;
            if (PlayerBody.Body)
            {
                PlayerBody.Body->SetAnimInstanceClass(UDniproHeroAnim::StaticClass());
                if (auto* Anim=Cast<UDniproHeroAnim>(PlayerBody.Body->GetAnimInstance())) Anim->Clips=&StreetLife::Clips;
                PlayerBody.BodyYaw=PlayerBody.Body->GetRelativeRotation().Yaw;
                PlayerBody.Avatar=Avatar;
                Wear(PlayerBody,TEXT("sneaker_dark"));
                for (auto* Part:PlayerBody.Parts) Part->SetVisibility(false);
            }
            else Avatar->Destroy();
        }
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_HERO metahuman=%d clips=%d"),PlayerBody.Avatar?1:0,StreetLife::Clips.Valid()?1:0);
    return PlayerBody.Parts.Num()==Human.Num();
}

// The hero's body: on foot it stands on FootZ (jumps included); in a vehicle
// it sits on the scooter or behind the wheel, hands on the bars or the rim.
void ADniproPawn::PlaceHero(double Dt)
{
    auto* Avatar=PlayerBody.Avatar;
    auto* Body=PlayerBody.Body;
    if (!Avatar || !Body) return;
    if (Rider) Rider->SetVisibility(false);
    const bool Seen=!CameraPose.hide;
    Avatar->SetActorHiddenInGame(!Seen);
    for (auto* Shoe:PlayerBody.Shoes) Shoe->SetVisibility(Seen);
    auto* Anim=Cast<UDniproHeroAnim>(Body->GetAnimInstance());
    if (!Anim) return;
    auto& G=Anim->Gait;
    const auto& Sim=State.Sim;
    // From the old place to the new over about half a second, a little up
    // and over the saddle.
    Mount=FMath::Max(0.,Mount-Dt/.55);
    auto Settle=[&](const FVector& Where,const FQuat& Turn)
    {
        const double T=1.-Mount,U=T*T*(3.-2.*T);
        const FVector Over(0.,0.,Active==0?13.*std::sin(UE_PI*T):0.);
        Avatar->SetActorLocationAndRotation(Mount>0.?FMath::Lerp(MountFrom.GetLocation(),Where,U)+Over:Where,
            Mount>0.?FQuat::Slerp(MountFrom.GetRotation(),Turn,U):Turn);
    };
    const FQuat Facing=FRotator(0.,-90.-PlayerBody.BodyYaw,0.).Quaternion();
    if (Active<0)
    {
        G.Sway=FVector2D::ZeroVector;
        G.Tilt=0.f;
        // The ground under each foot, where the last pose left it.
        for (int32 Side=0;Side<2;++Side)
        {
            const FVector Foot=Body->GetBoneLocation(Side?TEXT("foot_r"):TEXT("foot_l"));
            const double Level=City && !FootAir?City->GroundAt(FVector2D(Foot.X,Foot.Y))-FootZ*100.:0.;
            G.Floor[Side]=FMath::Abs(Level)<32.?float(Level):0.f;
        }
        G.Seated=0.f;
        G.Grip=0;
        G.Fit=false;
        G.Air=FootAir;
        G.Vertical=float(FootVz);
        G.Speed=float(FMath::Abs(Sim.speed));
        G.Direction=Sim.speed>.07?float(FMath::UnwindRadians(Sim.course()-Sim.yaw)):0.f;
        G.Want=float(Sim.wish);
        G.Brake=float(Dnipro::DriveSim::footBrake);
        G.Style=0;
        G.Down=Stagger>.35;
        G.Shut=Stagger>.9;
        // The head follows the view as far as a neck goes.
        const double Glance=FMath::UnwindRadians(Sim.eye-Sim.yaw);
        G.Look=!State.Aiming && Stagger<=0. && FMath::Abs(Glance)>.2 && FMath::Abs(Glance)<1.9;
        G.LookAt=DniproSpace::Location(Sim.x+std::sin(Sim.eye)*12.,Sim.y+std::cos(Sim.eye)*12.,
            FootZ+1.62+12.*FMath::Clamp(std::tan(CameraPose.pitch)+.2,-.3,.3));
        G.Arms=State.Weapon==1?2:1;
        G.Aim=State.Aiming;
        // The chest turns the pistol onto the point under the crosshair
        // (HeroAnim Aim), so the clip itself stays level.
        G.AimPitch=0.f;
        {
            const auto& C=CameraPose;
            G.AimAt=AimAhead?DniproSpace::Location(Sim.x+std::sin(Sim.yaw)*40.,Sim.y+std::cos(Sim.yaw)*40.,FootZ+1.4):
                    DniproSpace::Location(C.x,C.y,C.height)+
                    FRotator(FMath::RadiansToDegrees(C.pitch),FMath::RadiansToDegrees(C.yaw),0).Vector()*4000.;
        }
        G.Attack=float(Swing);
        G.Move=HeroMove;
        G.Hit=float(HeroHit);
        G.HitHead=false;
        G.Crouch=false;
        // Running round a bend he tips into it.
        const double Rate=Dt>1e-4?FMath::UnwindRadians(Sim.yaw-LastYaw)/Dt:0.;
        LastYaw=Sim.yaw;
        const double Tip=Sim.speed>2. && !FootAir?FMath::Clamp(.62*std::atan(Sim.speed*FMath::Clamp(Rate,-4.,4.)/9.81),-.19,.19):0.;
        TurnLean+=(Tip-TurnLean)*(1.-std::exp(-7.*Dt));
        Settle(DniproSpace::Location(Sim.x,Sim.y,FootZ+.02),
            FRotator(0.,FMath::RadiansToDegrees(Sim.yaw),FMath::RadiansToDegrees(TurnLean)).Quaternion()*Facing);
        return;
    }
    const auto& V=Vehicles[Active];
    const bool Scooter=Active==0;
    TurnLean=0.;
    LastYaw=Sim.yaw;
    // The driver's hip point, heel and hands in the vehicle model (cm, +X
    // front, +Y right, +Z up; fleet.json, or typical for a small car).
    FVector Hip=V.SeatHip,Grip=V.SeatGrip;
    FVector2D Heel=V.SeatHeel;
    if (Hip.IsNearlyZero())
    {
        Hip=FVector(V.Length*5.,-V.Width*22.,52.);
        Heel=FVector2D(Hip.X+80.,27.);
        Grip=FVector(Hip.X+40.,Hip.Z+42.,16.);
    }
    // The seated clip has its hips SeatPelvis off its root: put the root so
    // the hips land on the seat, then reach feet and hands to the vehicle.
    const FVector Pelvis=StreetLife::Clips.SeatPelvis;
    const FVector Root(Hip.X-Pelvis.Y,Hip.Y+Pelvis.X,Hip.Z-Pelvis.Z);
    auto Local=[&Root](double X,double Y,double Z){ return FVector(-(Y-Root.Y),X-Root.X,Z-Root.Z); };
    const double Feet=Scooter?12.:10.;
    G.Fit=true;
    G.Feet[0]=Local(Heel.X,Hip.Y-Feet,Heel.Y+9.);
    G.Feet[1]=Local(Heel.X,Hip.Y+Feet,Heel.Y+9.);
    // The model of the scooter leans on its stand: its upright frame.
    const FQuat Stand=Scooter?FRotator(0.,0.,-ScooterStand).Quaternion():FQuat::Identity;
    if (Scooter)
    {
        // The hands turn with the bars about the steering head.
        const FVector Head(55.5,0.,21.9);
        const FQuat Bars(FVector(-.293,0.,.956),Sim.road);
        for (int32 Side=0;Side<2;++Side)
        {
            const FVector At=Head+Bars.RotateVector(FVector(Grip.X,Side?Grip.Z:-Grip.Z,Grip.Y)-Head);
            G.Hands[Side]=Local(At.X,At.Y,At.Z);
        }
        // Standing still he props it up with his left foot.
        const double Down=1.-FMath::SmoothStep(0.,1.,V.Upright);
        const FVector Ground=Stand.UnrotateVector(FVector(Hip.X+22.,-33.,9.));
        G.Feet[0]=FMath::Lerp(G.Feet[0],Local(Ground.X,Ground.Y,Ground.Z),Down)+
            FVector(5.,0.,7.)*std::sin(UE_PI*Down);
    }
    else
    {
        // The hands go round with the rim, as far as they go without letting go.
        const double Turn=FMath::Clamp(Sim.road*4.2,-1.35,1.35);
        const FVector Up(.42,0.,.9);
        for (int32 Side=0;Side<2;++Side)
        {
            const double A=Side?Turn:Turn+UE_PI;
            const FVector At=FVector(Grip.X,Hip.Y,Grip.Y)+
                (FVector(0.,1.,0.)*std::cos(A)-Up*std::sin(A))*Grip.Z;
            G.Hands[Side]=Local(At.X,At.Y,At.Z);
        }
    }
    // The body gives way to the pushes of the drive, and on the scooter
    // crouches a little with the wind.
    const double Pull=FMath::Clamp(Sim.surge,-11.,7.),Push=FMath::Clamp(Sim.sway,-10.,10.);
    G.Sway=Scooter?FVector2D(.03+.11*FMath::Min(1.,FMath::Abs(Sim.speed)/17.)-.013*Pull,
                             -.22*Sim.lean+.075*(1.-V.Upright)):
                   FVector2D(-.012*Pull,-.0125*Push);
    G.Tilt=float(FMath::DegreesToRadians(V.Roll-(Scooter?ScooterStand:0.)));
    G.Floor[0]=G.Floor[1]=0.f;
    G.Seated=1.f;
    G.Grip=Scooter?1:2;
    G.Arms=0;
    G.Aim=false;
    G.Attack=G.Hit=-1.f;
    G.Air=false;
    G.Speed=0.f;
    G.Direction=0.f;
    G.Down=false;
    // Eyes into the bend.
    const double Glance=FMath::Clamp(Sim.road*1.5+FMath::UnwindRadians(Sim.eye-Sim.yaw)*(Sim.orbit!=0.?.6:0.),-1.1,1.1);
    G.Look=true;
    G.LookAt=DniproSpace::Location(V.Position.X+std::sin(V.Heading+Glance)*30.,V.Position.Y+std::cos(V.Heading+Glance)*30.,
        V.Height+(Hip.Z+72.)*.01-.6);
    // He sits on the sprung, leaning body.
    const FTransform Frame=V.Body->GetComponentTransform();
    Settle(Frame.TransformPosition(Stand.RotateVector(Root)),Frame.GetRotation()*Stand*Facing);
}

float ADniproPawn::Terrain(const FVector2D& At) const
{
    if (State.Studio)
        return FMath::Clamp(float((FMath::Abs(At.Y-1695.)-1.9)*.29+.27),.27f,.96f);
    float Result=.89f;
    for (const int32 Index:LocalStreets)
    {
        const auto& Lane=Streets[Index];
        const double Edge=(StreetLife::Closest(Lane,At)-At).Size()-.5*Lane.Width;
        if (Edge<1.3)
        {
            const double Shoulder=FMath::Clamp((Edge+.42)*.64,0.,1.);
            Result=FMath::Min(Result,float(Lane.Loose+(.9-Lane.Loose)*Shoulder));
        }
    }
    // Pavements, yards and slabs away from the carriageway.
    const FVector Here=DniproSpace::Location(At.X,At.Y);
    if (Result>.12f && City && City->HardAt(FVector2D(Here.X,Here.Y))) Result=.12f;
    return Result;
}

void ADniproPawn::UpdateLife(double Dt,bool Jump)
{
    StreetLife::Terrain=City;
    StreetLife::Crowd=&Neighbours;
    const auto& Drive=State.Sim;
    const FVector2D Here(Drive.x,Drive.y);
    const bool OnFoot=Active<0 && !CameraPose.hide;
    Sit(Dt);
    if (PlayerBody.Active!=OnFoot) StreetLife::Show(PlayerBody,OnFoot);
    if (OnFoot)
    {
        PlayerBody.At=Here;
        PlayerBody.Heading=Drive.yaw;
        if (Jump) PlayerBody.Stride=PlayerBody.Run=0.;
        const double Pace=FMath::Abs(Drive.speed);
        StreetLife::Advance(PlayerBody,Pace*Dt,StreetLife::Ease((Pace-1.65)/3.9),Dt);
        StreetLife::Pose(PlayerBody,Elapsed);
    }
    PlaceHero(Dt);
    PlaceWeapon();
    StreetLife::HeroEye=PlayerBody.Avatar && !CameraPose.hide?
        DniproSpace::Location(Drive.x,Drive.y,(Active<0?FootZ:GroundM)+1.6):FVector::ZeroVector;
    const FVector2D Forward(std::sin(Drive.eye),std::cos(Drive.eye));
    const double Move=(Here-LastCenter).Size();
    if (Jump || Move>24.)
    {
        LastCenter=Here;
        LocalStreets.Reset();
        for (int32 I=0;I<Streets.Num();++I)
            if ((StreetLife::Closest(Streets[I],Here)-Here).SizeSquared()<135.*135.) LocalStreets.Add(I);
    }
    const bool Reset=Jump && (Move>6. || State.Studio);
    for (auto& N:Neighbours)
        if (N.Active && (Reset || State.Studio || (N.At-Here).SizeSquared()>123.*123.))
            StreetLife::Show(N,false);
    if (State.Studio) return;
    Repopulate-=Dt;
    if (Reset || Repopulate<=0.)
    {
        Repopulate=.97;
        struct FPath { FVector2D A,B,P; double Score; };
        TArray<FPath> Routes;
        FRandomStream RNG(FMath::FloorToInt(Here.X*63.+Here.Y*207.));
        auto TryPath=[&](FVector2D A,FVector2D B)
        {
            const FVector2D Step=B-A;
            const double L=Step.Size();
            if (L<4.) return;
            const auto P=A+Step*RNG.FRandRange(.22f,.78f);
            const double D=(Here-P).Size();
            if (D<(Reset?5.3:61.)||D>111.) return;
            for (int32 K=0;K<=FMath::CeilToInt(L);++K)
            {
                const auto Point=A+Step*(double(K)/FMath::CeilToInt(L));
                if (Busy(Point.X,Point.Y,.35,-1)) return;
            }
            const double Along=FVector2D::DotProduct(Forward,P-Here)/D;
            Routes.Add({A,B,P,D+FMath::Max(0.,.92-Along)*18.+RNG.FRandRange(.1f,5.f)});
        };
        for (int32 Index:LocalStreets)
        {
            const auto& S=Streets[Index];
            if (S.Length<5.) continue;
            const FVector2D Right(S.Axis.Y,-S.Axis.X);
            const int32 Sides=S.Width>4.?2:1;
            for (int32 J=0;J<Sides;++J)
            {
                const auto Shift=Right*(Sides==2?(J?1.:-1.)*(S.Width*.5+1.04):.19);
                const int32 Pieces=FMath::Max(1,FMath::CeilToInt(S.Length/17.));
                for (int32 K=0;K<Pieces;++K)
                {
                    const auto Start=S.A+Shift+S.Axis*(K*S.Length/Pieces+.38);
                    TryPath(Start,Start+S.Axis*(S.Length/Pieces-.76));
                }
            }
        }
        // Two strips along the dry sand between the water and the sunshades.
        if (State.Town.Beach.Num()==2)
        {
            const FVector2D South=State.Town.Beach[0],Middle=(South+State.Town.Beach[1])*.5;
            const FVector2D Bank=(State.Town.Beach[1]-South).GetSafeNormal();
            if (FMath::Abs(Here.X-Middle.X)<142. && FMath::Abs(Here.Y-Middle.Y)<137.) for (int32 I=0;I<5;++I)
            {
                const auto A=South+Bank*(1.5+I*12.)-FVector2D(Bank.Y,-Bank.X)*(I%2?1.95:7.15);
                TryPath(A,A+Bank*10.);
            }
        }
        Routes.Sort([](const FPath& A,const FPath& B){return A.Score<B.Score;});
        int32 Route=0;
        for (int32 I=0;I<Neighbours.Num() && Route<Routes.Num();++I)
        {
            auto& N=Neighbours[I];
            if (N.Active) continue;
            const auto& Path=Routes[Route++];
            if (Neighbours.ContainsByPredicate([&](const FNeighbour& Other){
                return Other.Active && (Other.At-Path.P).SizeSquared()<14.;
            })) { --I; continue; }
            Revive(N);
            N.From=Path.A; N.To=Path.B; N.At=Path.P;
            if (RNG.FRand()>.48f) Swap(N.From,N.To);
            N.Heading=std::atan2(N.To.X-N.At.X,N.To.Y-N.At.Y);
            N.Rest=RNG.FRand()<.28f?RNG.FRandRange(.6f,4.f):0.;
            N.Rate=RNG.FRandRange(.87f,1.29f)*(N.Species==1?1.28:N.Species==2?.57:1.06);
            N.Stumble=N.Recover=N.Flee=0.;
            N.Push=FVector2D::ZeroVector;
            N.Jogger=(I%7==0 && !N.Species) || (N.Species!=0 && I%4==1);
            N.Run=N.Jogger && N.Rest<=0.?1.:0.;
            N.Phase=RNG.FRandRange(-PI,PI);
            N.Stride=N.Rest>0?0:1.;
            StreetLife::Show(N,true);
        }
    }
    for (auto& N:Neighbours)
    {
        if (!N.Active) continue;
        if (Behave(N,Dt,Here)) continue;
        N.Rest-=Dt;
        N.Recover=FMath::Max(0.,N.Recover-Dt);
        N.Flee=FMath::Max(0.,N.Flee-Dt);
        const FVector2D To=N.To-N.At;
        auto Dir=To.GetSafeNormal();
        // Sweep the vehicle over the previous time step so a contact cannot
        // be missed at low frame rates. Teleports never produce an impact.
        bool Avoid=false;
        if (Active>=0 && !Jump && Dt>0 && N.Stumble<=0. && (FMath::Abs(Drive.speed)>1. || N.Recover>0.))
        {
            const auto& Car=Vehicles[Active];
            const double Speed=FMath::Abs(Drive.speed);
            const auto Motion=FVector2D(std::sin(Drive.yaw),std::cos(Drive.yaw))*(Drive.speed<0.?-1.:1.);
            const FVector2D Side(Motion.Y,-Motion.X);
            const auto Offset=N.At-Here;
            const double Ahead=FVector2D::DotProduct(Motion,Offset);
            const double Across=FVector2D::DotProduct(Side,Offset);
            const double Radius=N.Species==2?.16:.27;
            const double Gap=Car.Width*.5+Radius;
            const double Direction=Across<0?-1.:1.;
            const auto Escape=Side*Direction;
            const double Swept=FMath::Min(5.,Dt*Speed);
            const auto Centre=Here-Motion*(Swept*.5);
            // Individuals notice traffic at slightly different times. A
            // pedestrian picking themselves up also clears a stopped vehicle.
            const double Notice=.61+.19*std::sin(N.Rate*23.);
            const bool ClearVehicle=N.Recover>0. && std::abs(Ahead)<Car.Length*.5+.65;
            if (N.Recover<=0. && Speed>2.2 && Dnipro::RoadRules::touches(N.At.X,N.At.Y,
                 Radius,Centre.X,Centre.Y,Drive.yaw,Car.Width,Car.Length+Swept))
            {
                if (CarHit(N,Speed,Motion)) continue;
                N.Stumble=StreetLife::FallTime;
                N.Recover=N.Stumble+1.4;
                N.Push=Motion*FMath::Min(6.7,Speed*.42)+Escape*(1.9+Car.Width);
                N.Lean=Direction;
                N.Rest=0.;
            }
            else if ((ClearVehicle || (Ahead>-1. && Ahead<Car.Length*.5+Speed*Notice))
                     && FMath::Abs(Across)<Gap+.95)
            {
                const auto Edge=N.At+Escape*.32;
                if (!Busy(Edge.X,Edge.Y,.27,Active))
                {
                    Avoid=true;
                    N.Flee=1.55;
                    Dir=(Escape+Dir*.21).GetSafeNormal();
                }
            }
        }
        if (N.Stumble>0.)
        {
            const double Drag=std::exp(-2.92*Dt);
            const auto Next=N.At+N.Push*((1.-Drag)/2.92);
            if (!Busy(Next.X,Next.Y,.22,Active)) N.At=Next;
            N.Push*=Drag;
            N.Stumble=FMath::Max(0.,N.Stumble-Dt);
            N.Stride*=std::exp(-7.*Dt);
            if (N.Stumble<=0.) N.Flee=2.45;
            StreetLife::Pose(N,Elapsed);
            continue;
        }
        const double Desired=std::atan2(Dir.X,Dir.Y);
        const double Turn=FMath::UnwindRadians(Desired-N.Heading);
        const double Limit=(Avoid?11.:4.1)*Dt;
        N.Heading+=FMath::Clamp(Turn,-Limit,Limit);
        const bool Sprint=N.Flee>0. || N.Jogger;
        const double Step=N.Rate*Dt*(Sprint?(N.Species==0?2.47:2.22):1.);
        const auto P=N.At+Dir*Step;
        const double Buffer=Active<0?.64:Active==0?1.35:2.75;
        const bool Near=(P-Here).Size()<Buffer;
        bool Walk=Avoid || (N.Rest<=0 && FMath::Abs(Turn)<.38 && !Near);
        if (N.Mood==1 && Walk && Busy(P.X,P.Y,.28,Active))
        {
            // Blocked while running away: veer off rather than turn back.
            const double Veer=(std::fmod(N.Rate*97.,1.)<.5?1.:-1.)*1.2;
            const FVector2D Side(Dir.X*std::cos(Veer)-Dir.Y*std::sin(Veer),Dir.X*std::sin(Veer)+Dir.Y*std::cos(Veer));
            N.From=N.At;
            N.To=N.At+Side*20.;
            Walk=false;
        }
        else if ((!Avoid && To.Size()<.18) || (Walk && Busy(P.X,P.Y,.28,Active)))
        {
            Swap(N.From,N.To);
            N.Rest=.38+1.65*(1.+std::cos(Elapsed*N.Rate));
            Walk=false;
        }
        if (Walk) N.At=P;
        StreetLife::Advance(N,Walk?Step:0.,Walk && Sprint?1.:0.,Dt);
        StreetLife::Pose(N,Elapsed);
    }
}

// Old women and men on the benches by the entrances: the nearest benches
// to the hero within 70 m get one or two people (the same ones always, by
// the bench's index), sitting in Epic's bench loop; a pair turn to each other.
void ADniproPawn::Sit(double Dt)
{
    if (Sitters.IsEmpty() || !City) return;
    SitWait-=Dt;
    if (SitWait>0.) return;
    SitWait=1.3;
    const FVector2D Here(State.Sim.x,State.Sim.y);
    TArray<int32> Near;
    for (int32 I=0;I<City->Benches.Num();++I)
        if ((FVector2D(City->Benches[I])-Here).SizeSquared()<70.*70. && (I*7919)%3!=0) Near.Add(I);
    Near.Sort([&](int32 A,int32 B){
        return (FVector2D(City->Benches[A])-Here).SizeSquared()<(FVector2D(City->Benches[B])-Here).SizeSquared();});
    // Who sits where: (bench, place along the slats in metres).
    TArray<TPair<int32,double>> Places;
    for (const int32 I:Near)
    {
        if ((I*31)%2==0) { Places.Add({I,-.5}); Places.Add({I,.52}); }
        else Places.Add({I,(I%3-1)*.4});
    }
    for (int32 K=0;K<Sitters.Num();++K)
    {
        FNeighbour& N=Sitters[K];
        if (!Places.IsValidIndex(K)) { if (N.Active) StreetLife::Show(N,false); continue; }
        const FVector& B=City->Benches[Places[K].Key];
        const double A=B.Z,Along=Places[K].Value;
        // Facing away from the backrest (src/kit.py: backrest on local +v).
        const FVector2D U(std::cos(A),std::sin(A)),V(-std::sin(A),std::cos(A));
        const FVector2D Face=-V,Left(-Face.Y,Face.X);
        const double Heading=std::atan2(Face.X,Face.Y);
        const FVector2D Pelvis=FVector2D(B.X,B.Y)+U*Along+V*.06;
        // Benches are built up from zero (src/kit.py: the seat's top is at
        // .489), and the height map here often reads the seat itself.
        constexpr double Ground=0.;
        // The clip's hips sit 12.5 cm behind and 3 cm left of its root, 52.6 cm up.
        const FVector2D Root=Pelvis+Face*.125-Left*.03;
        N.At=Root;
        N.Heading=Heading;
        N.Avatar->SetActorLocationAndRotation(DniproSpace::Location(Root.X,Root.Y,Ground+.489+.015-.526),
            FRotator(0,FMath::RadiansToDegrees(Heading)-90.-N.BodyYaw,0));
        if (!N.Active) StreetLife::Show(N,true);
        if (auto* Anim=Cast<UDniproHeroAnim>(N.Body->GetAnimInstance()))
        {
            auto& G=Anim->Gait;
            G.Hold=StreetLife::Clips.Bench;
            G.Speed=0.f;
            G.Want=0.f;
            G.Style=1;
            G.Rate=float(N.Rate);
            // A pair on one bench turn their heads to each other (the talking
            // clip is a standing one, so it stays off seated bodies).
            const int32 Other=K%2==0?K+1:K-1;
            const bool Pair=Places.IsValidIndex(Other) && Places[Other].Key==Places[K].Key && Sitters.IsValidIndex(Other);
            G.Talk=false;
            G.Look=Pair;
            if (Pair)
            {
                const FVector2D P=FVector2D(B.X,B.Y)+U*Places[Other].Value+V*.06;
                G.LookAt=DniproSpace::Location(P.X,P.Y,Ground+1.15);
            }
        }
    }
}
