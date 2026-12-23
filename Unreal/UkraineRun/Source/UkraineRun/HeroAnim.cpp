#include "HeroAnim.h"
#include "Animation/AnimSequenceBase.h"
#include "Animation/AnimNodeBase.h"
#include "AnimationRuntime.h"
#include "BonePose.h"
#include "TwoBoneIK.h"
#include "Components/SkeletalMeshComponent.h"
#include <cmath>

namespace
{
double Ease(double Rate,double Dt) { return 1.-std::exp(-Rate*Dt); }
double Length(const UAnimSequenceBase* Clip) { return Clip?FMath::Max(.05,double(Clip->GetPlayLength())):1.; }
// The signed difference of two stride phases, folded into -.5 .. .5.
double Fold(double A) { return A-std::floor(A+.5); }

// Y at X in a table sorted by X; past its ends it carries on along the end
// segments (Extend) or holds the end values.
double Interp(const TArray<FVector2D>& T,double X,bool Extend)
{
    if (T.Num()==0) return 0.;
    if (T.Num()==1) return T[0].Y;
    int32 I=0;
    while (I<T.Num()-2 && X>T[I+1].X) ++I;
    const FVector2D A=T[I],B=T[I+1];
    double U=(X-A.X)/FMath::Max(1e-6,B.X-A.X);
    if (!Extend) U=FMath::Clamp(U,0.,1.);
    return A.Y+(B.Y-A.Y)*U;
}

// X where a table whose Y never decreases first reaches Y.
double Inverse(const TArray<FVector2D>& T,double Y,bool Extend)
{
    if (T.Num()==0) return 0.;
    if (T.Num()==1) return T[0].X;
    if (!Extend && Y<=T[0].Y) return T[0].X;
    int32 I=0;
    while (I<T.Num()-2 && Y>T[I+1].Y) ++I;
    const FVector2D A=T[I],B=T[I+1];
    if (B.Y-A.Y<1e-6) return Extend?B.X:FMath::Clamp(B.X,T[0].X,T.Last().X);
    double U=(Y-A.Y)/(B.Y-A.Y);
    if (!Extend) U=FMath::Clamp(U,0.,1.);
    return A.X+(B.X-A.X)*U;
}

// Which two direction loops cover a travel direction (0 forward, 1 right,
// 2 back, 3 left) and how far between them.
void Sector(double Heading,int32& A,int32& B,double& W)
{
    double S=Heading/UE_HALF_PI;
    if (S<0.) S+=4.;
    const double F=std::floor(S);
    A=int32(F)%4;
    B=(A+1)%4;
    W=S-F;
}

const FDniproStride& Or(const FDniproStride& Want,const FDniproStride& Else) { return Want.Valid()?Want:Else; }
}

double FDniproStride::Length() const { return ::Length(Clip); }

double FDniproStride::Cycles() const
{
    if (Knots.Num()<2) return 1.;
    const double Span=Knots.Last().X-Knots[0].X,Phases=Knots.Last().Y-Knots[0].Y;
    if (Phases<=0. || Span<=0.) return 1.;
    // Seconds per stride cycle from the plants, then whole cycles per loop.
    return FMath::Max(1.,double(FMath::RoundToInt(Length()/(Span/Phases))));
}

double FDniproStride::LoopTime(double Phase) const
{
    const double L=Length();
    if (Knots.Num()<2) return std::fmod(std::fmod(Phase,1.)+1.,1.)*L;
    const double C=Cycles();
    // The knots repeated one loop earlier and later, so any phase falls
    // between two of them.
    TArray<FVector2D> Ring;
    Ring.Reserve(Knots.Num()*3);
    for (int32 Shift=-1;Shift<=1;++Shift)
        for (const FVector2D& K:Knots) Ring.Add(FVector2D(K.X+Shift*L,K.Y+Shift*C));
    const double First=Knots[0].Y;
    const double Want=First+std::fmod(std::fmod(Phase-First,C)+C,C);
    const double T=Inverse(Ring,Want,true);
    return std::fmod(std::fmod(T,L)+L,L);
}

double FDniproStride::PhaseAt(double Time) const { return Interp(Knots,Time,true); }

double FDniproStride::TimeAfter(double Phase,double From) const
{
    if (Knots.Num()<2) return From;
    const double Now=PhaseAt(From);
    const double Want=Now+std::fmod(std::fmod(Phase-Now,1.)+1.,1.);
    return FMath::Clamp(Inverse(Knots,Want,true),From,Length());
}

double FDniproStride::TimeAtDistance(double Cm) const { return Path.Num()?Inverse(Path,Cm,false):0.; }
double FDniproStride::DistanceAt(double Time) const { return Path.Num()?Interp(Path,Time,false):0.; }

double FDniproStride::TimeAtYaw(double Degrees) const
{
    if (Yaw.Num()==0) return 0.;
    TArray<FVector2D> Turned;
    Turned.Reserve(Yaw.Num());
    double Most=0.;
    for (const FVector2D& Y:Yaw) Turned.Add(FVector2D(Y.X,Most=FMath::Max(Most,FMath::Abs(Y.Y))));
    return Inverse(Turned,Degrees,false);
}

void FDniproHeroProxy::PreUpdate(UAnimInstance* Instance,float DeltaSeconds)
{
    FAnimInstanceProxy::PreUpdate(Instance,DeltaSeconds);
    const auto* Hero=CastChecked<UDniproHeroAnim>(Instance);
    Gait=Hero->Gait;
    Clips=Hero->Clips;
    if (const auto* Mesh=Instance->GetSkelMeshComponent()) Owner=Mesh->GetComponentTransform();
}

void FDniproHeroProxy::Update(float DeltaSeconds)
{
    FAnimInstanceProxy::Update(DeltaSeconds);
    if (!Clips || !Clips->Valid()) return;
    const double Dt=FMath::Clamp(double(DeltaSeconds),0.,.1);
    if (Gait.Air && !WasAir) { JumpTime=Gait.Vertical>.5?0.:10.; FallTime=0; }
    if (!Gait.Air && WasAir) LandTime=0;
    WasAir=Gait.Air;
    IdleTime+=Dt*Gait.Rate;
    JumpTime+=Dt;
    LandTime+=Dt;
    if (Gait.Air) FallTime+=Dt;
    DownTime=Gait.Down?DownTime+Dt:0.;

    const double JumpLength=Length(Clips->Jump),LandLength=Length(Clips->Land);
    const bool Rising=Gait.Air && JumpTime<JumpLength*.85 && Gait.Vertical>-1.2;
    WJump+=((Rising?1.:0.)-WJump)*Ease(14,Dt);
    WFall+=((Gait.Air && !Rising?1.:0.)-WFall)*Ease(9,Dt);
    // A short landing, cut harder the faster the hero is already moving away.
    const double Settle=Gait.Speed>2.5?.35:.6;
    WLand+=((!Gait.Air && LandTime<LandLength*Settle?1.:0.)-WLand)*Ease(16,Dt);
    WDown+=((Gait.Down?1.:0.)-WDown)*Ease(Gait.Down?12.:2.4,Dt);
    WSeat+=(FMath::Clamp(double(Gait.Seated),0.,1.)-WSeat)*Ease(7,Dt);
    WLook+=((Gait.Look?1.:0.)-WLook)*Ease(3.2,Dt);
    WArms+=((Gait.Arms==2?1.:0.)-WArms)*Ease(9,Dt);
    WAim+=((Gait.Aim?1.:0.)-WAim)*Ease(14,Dt);
    WCrouch+=((Gait.Crouch?1.:0.)-WCrouch)*Ease(6,Dt);
    WTalk+=((Gait.Talk && Gait.Speed<.3f?1.:0.)-WTalk)*Ease(2.5,Dt);
    const bool Stands=!Gait.Air && !Gait.Down && Gait.Seated<.5f;
    for (int32 I=0;I<2;++I)
        FloorZ[I]+=((Stands?FMath::Clamp(double(Gait.Floor[I]),-30.,30.):0.)-FloorZ[I])*Ease(17,Dt);
    // The torso follows the car's pushes with a little lag.
    Sway+=(Gait.Sway-Sway)*Ease(7,Dt);
    Tilt+=(double(Gait.Tilt)-Tilt)*Ease(12,Dt);

    const int32 Style=FMath::Clamp(Gait.Style,0,1);
    Set=Clips->Styles[Style].Valid()?&Clips->Styles[Style]:Clips->Styles[0].Valid()?&Clips->Styles[0]:nullptr;
    const double Walk=Set?Set->WalkSpeed():Clips->WalkSpeed,RunSpeed=Set?Set->JogSpeed():Clips->RunSpeed;
    const double Speed=Gait.Air?Move*Walk+Run*(RunSpeed-Walk):double(Gait.Speed);
    if (Set)
    {
        UpdateStrides(Dt,Speed);
    }
    else
    {
        Move+=(FMath::Clamp(Speed/(Walk*.8),0.,1.)-Move)*Ease(8,Dt);
        Run+=(FMath::Clamp((Speed-Walk)/(RunSpeed-Walk),0.,1.)-Run)*Ease(6,Dt);
        // Walk and run share one stride phase: the blend never crosses its feet.
        const double Stride=FMath::Lerp(Walk*Length(Clips->Walk),RunSpeed*Length(Clips->Run),Run);
        if (!Gait.Air && Speed>.05) Phase=std::fmod(Phase+Speed*Dt/FMath::Max(.3,Stride),1.);
    }

    UpdateFace(Dt);
    if (Gait.Look)
    {
        // From the eyes, not from the feet.
        const FVector Local=Owner.InverseTransformPosition(Gait.LookAt)-FVector(0.,0.,FMath::Lerp(166.,128.,WSeat));
        if (!Local.IsNearlyZero()) LookLocal=FMath::Lerp(LookLocal,Local.GetSafeNormal(),float(Ease(6,Dt)));
    }
}

// Metres of one stride cycle of the loops now playing.
double FDniproHeroProxy::CycleDistance() const
{
    int32 A,B;
    double W;
    Sector(Heading,A,B,W);
    auto Dir=[&](const FDniproStride* Loops)
    {
        return FMath::Lerp(Or(Loops[A],Loops[0]).CycleDistance(),Or(Loops[B],Loops[0]).CycleDistance(),W);
    };
    double D=FMath::Lerp(Dir(Set->Walks),Dir(Set->Jogs),Run);
    if (Set->Sprint.Valid()) D=FMath::Lerp(D,Set->Sprint.CycleDistance(),Sprint);
    return FMath::Max(.3,D);
}

// The Game Animation Sample gait: loops blended by speed and direction on
// the stride phase; a start shown at the moment of the clip that has covered
// as much ground as the body; a stop entered where the clip has as much
// ground left as the body will still slide, on the foot the stride is on;
// quarter turns on the spot matched to the angle the body turns; and now and
// then a fidget while standing.
void FDniproHeroProxy::UpdateStrides(double Dt,double Speed)
{
    const double WalkV=Set->WalkSpeed(),JogV=Set->JogSpeed(),SprintV=Set->SprintSpeed();
    const bool Ground=!Gait.Air && !Gait.Down && WSeat<.5;
    const double Want=Gait.Want<0.f?Speed:double(Gait.Want);
    const double Brake=FMath::Max(1.,double(Gait.Brake));
    if (Speed>.1) Heading=FMath::UnwindRadians(Heading+FMath::UnwindRadians(double(Gait.Direction)-Heading)*Ease(10,Dt));
    const bool Ahead=FMath::Abs(Heading)<.7;
    Move+=(FMath::Clamp(Speed/.6,0.,1.)-Move)*Ease(10,Dt);
    Run+=(FMath::Clamp((Speed-WalkV*.95)/FMath::Max(.3,JogV-WalkV*.95),0.,1.)-Run)*Ease(6,Dt);
    Sprint+=(FMath::Clamp((Speed-JogV)/FMath::Max(.3,SprintV-JogV),0.,1.)*(Ahead?1.:0.)-Sprint)*Ease(5,Dt);
    auto Gear=[&](double V){ return V>(JogV+SprintV)*.5?2:V>(WalkV+JogV)*.5?1:0; };

    // Starting off from a standstill.
    const double WasStill=StillTime;
    StillTime=Speed<.15?StillTime+Dt:0.;
    if (!Start && Ground && WasStill>.2 && Speed>=.15 && Want>.3 && Ahead)
    {
        const FDniproStride& Clip=Set->Starts[Gear(Want)];
        if (Clip.Valid() && Clip.Path.Num())
        {
            Start=&Clip;
            StartTime=StartDistance=0.;
            StartBase=std::floor(Phase)+2.;
            WStart=1.;
            Stop=nullptr;
            WStop=0.;
        }
    }
    if (Start)
    {
        StartDistance+=Speed*Dt*100.;
        StartTime=FMath::Clamp(Start->TimeAtDistance(StartDistance),StartTime+Dt*.5,StartTime+Dt*2.);
        Phase=StartBase+Start->PhaseAt(StartTime);
        // Handed over to the loops between the third and fourth plant.
        const auto& K=Start->Knots;
        const double From=Start->DistanceAt(K[FMath::Min(2,K.Num()-1)].X);
        const double To=FMath::Max(From+20.,Start->DistanceAt(K[FMath::Min(3,K.Num()-1)].X));
        double Target=FMath::Clamp((To-Start->DistanceAt(StartTime))/(To-From),0.,1.);
        if (Want<.1 || !Ground || !Ahead) Target=0.;
        WStart+=(Target-WStart)*Ease(12,Dt);
        if (StartTime>=Start->Length()-.02 || (Target<=0. && WStart<.01)) { Start=nullptr; WStart=0.; }
    }

    // Coming to a halt.
    if (!Stop && Ground && Gait.Want>=0.f && Want<.1 && Speed>.6 && Ahead)
    {
        const int32 G=Gear(Speed);
        const double Slide=Speed/Brake*100.;
        double Best=2.;
        for (int32 Side=0;Side<2;++Side)
        {
            const FDniproStride& Clip=Set->Stops[G][Side];
            if (!Clip.Valid() || !Clip.Path.Num()) continue;
            const double T=Clip.TimeAtDistance(FMath::Max(0.,Clip.Distance()-Slide));
            const double Off=FMath::Abs(Fold(Clip.PhaseAt(T)-Phase));
            if (Off<Best) { Best=Off; Stop=&Clip; StopTime=T; }
        }
        if (Stop)
        {
            StopBase=Phase-Stop->PhaseAt(StopTime);
            Start=nullptr;
            WStart=0.;
        }
    }
    if (Stop)
    {
        const double L=Stop->Length();
        const double Matched=Stop->TimeAtDistance(FMath::Max(0.,Stop->Distance()-Speed/Brake*100.));
        StopTime=FMath::Min(L,FMath::Max(StopTime+Dt*(Speed<.1?1.:.5),Matched));
        Phase=StopBase+Stop->PhaseAt(StopTime);
        const bool Cancel=Want>.3 || !Ground;
        const bool Done=StopTime>=L-.05;
        WStop+=((Cancel || Done?0.:1.)-WStop)*Ease(Cancel?10.:Done?4.:14.,Dt);
        if ((Cancel || Done) && WStop<.01) { Stop=nullptr; WStop=0.; }
    }
    if (!Start && !Stop && !Gait.Air && Speed>.05) Phase+=Speed*Dt/CycleDistance();
    if (Phase>1000.) Phase-=840.;

    // Turning on the spot: the feet step round with the body.
    const double Yaw=FMath::DegreesToRadians(Owner.Rotator().Yaw);
    const double Turned=HaveYaw?FMath::UnwindRadians(Yaw-LastYaw):0.;
    LastYaw=Yaw;
    HaveYaw=true;
    YawRate+=(Turned/FMath::Max(Dt,1e-3)-YawRate)*Ease(12,Dt);
    const bool Turn=Ground && Speed<.2 && !Stop && FMath::Abs(YawRate)>.9;
    if (Turn)
    {
        const FDniproStride* Way=YawRate>0.?&Set->TurnRight:&Set->TurnLeft;
        if (Way!=Turning || !Turning) { Turning=Way; TurnAngle=0.; }
        TurnAngle+=FMath::RadiansToDegrees(FMath::Abs(Turned));
        const double Full=FMath::Max(30.,FMath::Abs(Turning->Turn));
        if (TurnAngle>Full) TurnAngle-=Full;
        TurnTime=Turning->TimeAtYaw(TurnAngle);
    }
    WTurn+=((Turn && Turning && Turning->Ready()?1.:0.)-WTurn)*Ease(Turn?10.:4.,Dt);
    if (!Turn && WTurn<.01) Turning=nullptr;

    // Now and then a fidget while standing about.
    const bool Idle=Ground && Speed<.05 && !Stop && !Start && WTurn<.05 && !Gait.Talk && !Gait.Look &&
                    Gait.Arms<2 && !Gait.Crouch && Gait.Attack<0.f && Gait.Hit<0.f;
    StandTime=Idle?StandTime+Dt:0.;
    if (!Break && Idle && StandTime>NextBreak && Set->Breaks.Num())
    {
        Break=Set->Breaks[(Breaks+int32(Gait.Rate*97.f))%Set->Breaks.Num()];
        ++Breaks;
        BreakTime=0.;
    }
    if (Break)
    {
        BreakTime+=Dt;
        const double L=Length(Break);
        WBreak+=((Idle && BreakTime<L-.5?1.:0.)-WBreak)*Ease(4,Dt);
        if (BreakTime>=L || (!Idle && WBreak<.02))
        {
            Break=nullptr;
            WBreak=0.;
            StandTime=0.;
            NextBreak=7.+std::fmod(Gait.Rate*13.7+Breaks*3.1,9.);
        }
    }
}

void FDniproHeroProxy::Sample(const UAnimSequenceBase* Clip,double Time,FPoseContext& Into) const
{
    FAnimationPoseData Data(Into);
    Clip->GetAnimationPose(Data,FAnimExtractContext(Time,false));
}

// The walk or jog loops for the travel direction, at the stride phase.
void FDniproHeroProxy::Travel(const FDniproStride* Loops,FPoseContext& Into,FPoseContext& Scratch,FPoseContext& Mix)
{
    int32 A,B;
    double W;
    Sector(Heading,A,B,W);
    const FDniproStride& First=Or(Loops[A],Loops[0]);
    const FDniproStride& Second=Or(Loops[B],Loops[0]);
    Sample(First.Clip,First.LoopTime(Phase),Into);
    if (W>.003 && &Second!=&First)
    {
        Sample(Second.Clip,Second.LoopTime(Phase),Scratch);
        FAnimationPoseData P(Into),Q(Scratch),R(Mix);
        FAnimationRuntime::BlendTwoPosesTogether(P,Q,float(1.-W),R);
        Into.Pose.CopyBonesFrom(Mix.Pose);
        Into.Curve.CopyFrom(Mix.Curve);
    }
}

bool FDniproHeroProxy::Strides(FPoseContext& Base,FPoseContext& Step,FPoseContext& Mix)
{
    if (!Set) return false;
    auto Blend=[](FPoseContext& One,FPoseContext& Two,double WeightTwo,FPoseContext& Out)
    {
        FAnimationPoseData A(One),B(Two),R(Out);
        FAnimationRuntime::BlendTwoPosesTogether(A,B,float(1.-WeightTwo),R);
    };
    auto Over=[&](FPoseContext& Pose,double Weight)
    {
        if (Weight<=.003) return;
        Blend(Base,Pose,FMath::Min(1.,Weight),Mix);
        Base.Pose.CopyBonesFrom(Mix.Pose);
        Base.Curve.CopyFrom(Mix.Curve);
    };
    Sample(Set->Idle,std::fmod(IdleTime,Length(Set->Idle)),Base);
    if (Break && WBreak>.003)
    {
        Sample(Break,FMath::Min(BreakTime,Length(Break)-.001),Step);
        Over(Step,WBreak);
    }
    if (Turning && WTurn>.003)
    {
        Sample(Turning->Clip,TurnTime,Step);
        Over(Step,WTurn);
    }
    if (Move>.003)
    {
        FPoseContext Loco(this),Scratch(this),Third(this);
        Travel(Set->Walks,Loco,Scratch,Third);
        if (Run>.003)
        {
            Travel(Set->Jogs,Step,Scratch,Third);
            Blend(Loco,Step,Run,Third);
            Loco.Pose.CopyBonesFrom(Third.Pose);
            Loco.Curve.CopyFrom(Third.Curve);
        }
        if (Sprint>.003 && Set->Sprint.Valid())
        {
            Sample(Set->Sprint.Clip,Set->Sprint.LoopTime(Phase),Step);
            Blend(Loco,Step,Sprint,Third);
            Loco.Pose.CopyBonesFrom(Third.Pose);
            Loco.Curve.CopyFrom(Third.Curve);
        }
        Over(Loco,Move);
    }
    if (Start && WStart>.003)
    {
        Sample(Start->Clip,StartTime,Step);
        Over(Step,WStart);
    }
    if (Stop && WStop>.003)
    {
        Sample(Stop->Clip,FMath::Min(StopTime,Stop->Length()-.001),Step);
        Over(Step,WStop);
    }
    return true;
}

bool FDniproHeroProxy::Evaluate(FPoseContext& Output)
{
    if (!Clips || !Clips->Valid())
    {
        Output.ResetToRefPose();
        return true;
    }
    auto Blend=[this](FPoseContext& One,FPoseContext& Two,double WeightTwo,FPoseContext& Out)
    {
        FAnimationPoseData A(One),B(Two),R(Out);
        FAnimationRuntime::BlendTwoPosesTogether(A,B,float(1.-WeightTwo),R);
    };
    FPoseContext Base(this),Step(this),Mix(this);
    if (Gait.Hold)
    {
        Sample(Gait.Hold,std::fmod(IdleTime+Gait.Rate*11.,Length(Gait.Hold)),Base);
    }
    else if (!Strides(Base,Step,Mix))
    {
        Sample(Clips->Idle,std::fmod(IdleTime,Length(Clips->Idle)),Base);
        if (Move>.003)
        {
            FPoseContext Loco(this);
            const double P=std::fmod(Phase,1.);
            Sample(Clips->Walk,P*Length(Clips->Walk),Loco);
            if (Run>.003)
            {
                Sample(Clips->Run,P*Length(Clips->Run),Step);
                Blend(Loco,Step,Run,Mix);
                Blend(Base,Mix,Move,Loco);
            }
            else
            {
                Blend(Base,Loco,Move,Mix);
                Blend(Mix,Mix,0.,Loco);
            }
            Blend(Loco,Loco,0.,Base);
        }
    }
    auto Mixin=[&](const UAnimSequenceBase* Clip,double Time,double Weight)
    {
        if (Weight<=.003) return;
        Sample(Clip,FMath::Clamp(Time,0.,Length(Clip)-.001),Step);
        Blend(Base,Step,FMath::Min(1.,Weight),Mix);
        Blend(Mix,Mix,0.,Base);
    };
    Mixin(Clips->Jump,JumpTime,WJump);
    if (WFall>.003)
    {
        Sample(Clips->Fall,std::fmod(FallTime,Length(Clips->Fall)),Step);
        Blend(Base,Step,FMath::Min(1.,WFall),Mix);
        Blend(Mix,Mix,0.,Base);
    }
    Mixin(Clips->Land,LandTime,WLand);
    Mixin(Clips->Down,DownTime,WDown);
    if (Clips->Fights() && WSeat<.5)
    {
        if (Upper.Num()!=Base.Pose.GetNumBones())
        {
            // Spine and everything above it, eased in over the lower spine
            // so the walk still sways the hips.
            const FBoneContainer& Bones=Base.Pose.GetBoneContainer();
            Upper.Init(0.f,Base.Pose.GetNumBones());
            auto Find=[&](const TCHAR* Name)
            {
                const int32 Mesh=Bones.GetPoseBoneIndexForBoneName(FName(Name));
                return Mesh==INDEX_NONE?FCompactPoseBoneIndex(INDEX_NONE):Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
            };
            const FCompactPoseBoneIndex Spine=Find(TEXT("spine_01")),Mid=Find(TEXT("spine_02")),Neck=Find(TEXT("neck_01"));
            for (const FCompactPoseBoneIndex I:Base.Pose.ForEachBoneIndex())
                for (FCompactPoseBoneIndex P=I;P!=INDEX_NONE;P=Bones.GetParentBoneIndex(P))
                    if (P==Spine) { Upper[I.GetInt()]=I==Spine?.55f:I==Mid?.8f:1.f; break; }
            // The neck and head keep the gait's own motion: the MetaHuman face
            // rig corrects them, and a weapon clip's snap of the head (Lyra's
            // recoil) sent it to NaN.
            Neckless=Upper;
            for (const FCompactPoseBoneIndex I:Base.Pose.ForEachBoneIndex())
                for (FCompactPoseBoneIndex P=I;P!=INDEX_NONE;P=Bones.GetParentBoneIndex(P))
                    if (P==Neck) { Neckless[I.GetInt()]=0.f; break; }
        }
        const auto Played=[&](const UAnimSequenceBase* Clip,double Time,bool Loop)
        {
            const double L=Length(Clip);
            Sample(Clip,Loop?std::fmod(Time,L):FMath::Clamp(Time,0.,L-.001),Step);
        };
        if (WTalk>.003 && Clips->Talk)
        {
            // Two people stopped together talk with their hands.
            Played(Clips->Talk,IdleTime*.9+Gait.Rate*5.,true);
            Layer(Base,Step,WTalk*.85,false);
        }
        if (WCrouch>.003)
        {
            Played(Clips->Cower,IdleTime,true);
            Layer(Base,Step,WCrouch,true);
        }
        if (WArms>.003)
        {
            // The pistol held low, or raised to the sights and tilted with the aim.
            Played(Clips->PistolIdle,IdleTime,true);
            if (WAim>.003)
            {
                FPoseContext Sights(this),Slant(this);
                Sample(Clips->AimMid,0.,Sights);
                Sample(Gait.AimPitch>0.f?Clips->AimUp:Clips->AimDown,0.,Slant);
                Layer(Sights,Slant,FMath::Min(1.f,FMath::Abs(Gait.AimPitch)),true);
                Layer(Step,Sights,WAim,true);
            }
            Layer(Base,Step,WArms,false,false);
        }
        if (Gait.Attack>=0.f)
        {
            // A jab, a cross, a shot or a reload, eased in and out.
            const UAnimSequenceBase* Clip=Gait.Move==0?Clips->Jab:Gait.Move==1?Clips->Cross:
                                          Gait.Move==2?Clips->Shoot:Clips->Reload;
            const double L=Length(Clip),T=Gait.Attack;
            if (T<L)
            {
                Played(Clip,T,false);
                const double W=FMath::Clamp(FMath::Min(T/.06,(L-T)/.14),0.,1.);
                // Lyra's shot is a recoil laid over the held pose (a mesh-space
                // additive): add it, never blend toward its deltas.
                const EAdditiveAnimationType Kind=Clip->GetAdditiveAnimType();
                if (Kind==AAT_RotationOffsetMeshSpace)
                {
                    FAnimationPoseData Into(Base);
                    const FAnimationPoseData Delta(Step);
                    FAnimationRuntime::AccumulateMeshSpaceRotationAdditiveToLocalPose(Into,Delta,float(W));
                }
                else if (Kind==AAT_LocalSpaceBase)
                {
                    FAnimationPoseData Into(Base);
                    const FAnimationPoseData Delta(Step);
                    FAnimationRuntime::AccumulateAdditivePose(Into,Delta,float(W),AAT_LocalSpaceBase);
                }
                else Layer(Base,Step,W,false,Gait.Move<2);
            }
        }
        // The sights onto the target: the chest turns the raised arms.
        if (WArms>.003 && WAim>.003) Aim(Base,WAim*WArms);
        if (Gait.Hit>=0.f)
        {
            const UAnimSequenceBase* Clip=Gait.HitHead?Clips->HitHead:Clips->HitChest;
            const double L=Length(Clip),T=Gait.Hit;
            if (T<L)
            {
                Played(Clip,T,false);
                Layer(Base,Step,.9*FMath::Clamp(FMath::Min(T/.04,(L-T)/.2),0.,1.),true);
            }
        }
    }
    if (WSeat>.003 && Clips->Seat)
    {
        Sample(Clips->Seat,std::fmod(IdleTime,Length(Clips->Seat)),Step);
        Blend(Base,Step,FMath::Min(1.,WSeat),Mix);
        Blend(Mix,Mix,0.,Base);
        Reach(Base,WSeat);
    }
    Plant(Base,(1.-WSeat)*(1.-WDown)*(1.-FMath::Min(1.,WJump+WFall)));
    Turn(Base,WLook*(1.-WDown)*(1.-WSeat*.35));
    Face(Base);
    Guard(Base);
    Blend(Base,Base,0.,Output);
    return true;
}

// Blend another pose over this one, bone by bone: the whole body, or the
// upper body only (spine and up) so the legs keep walking.
void FDniproHeroProxy::Layer(FPoseContext& Base,const FPoseContext& Over,double Weight,bool Whole,bool Head) const
{
    if (Weight<=.003) return;
    const TArray<float>& Mask=Head?Upper:Neckless;
    for (const FCompactPoseBoneIndex I:Base.Pose.ForEachBoneIndex())
    {
        const double W=Weight*(Whole?1.:Mask.IsValidIndex(I.GetInt())?Mask[I.GetInt()]:0.);
        if (W>.001) Base.Pose[I].BlendWith(Over.Pose[I],float(FMath::Min(1.,W)));
    }
}

// Turn the chest so the pistol, which sits along the right hand from the
// wrist to the middle knuckle, points at AimAt: the rotation that takes the
// one direction to the other, shared by three spine bones (arms, neck and
// head ride along), at most 75 degrees.
void FDniproHeroProxy::Aim(FPoseContext& Pose,double Weight) const
{
    if (Weight<=.003 || Gait.AimAt.IsZero()) return;
    const FBoneContainer& Bones=Pose.Pose.GetBoneContainer();
    auto Find=[&](const TCHAR* Name)
    {
        const int32 Mesh=Bones.GetPoseBoneIndexForBoneName(FName(Name));
        return Mesh==INDEX_NONE?FCompactPoseBoneIndex(INDEX_NONE):Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
    };
    const FCompactPoseBoneIndex Hand=Find(TEXT("hand_r")),Knuckle=Find(TEXT("middle_01_r"));
    if (Hand==INDEX_NONE || Knuckle==INDEX_NONE) return;
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose.Pose);
    const FVector Wrist=Space.GetComponentSpaceTransform(Hand).GetLocation();
    const FVector Bore=(Space.GetComponentSpaceTransform(Knuckle).GetLocation()-Wrist).GetSafeNormal();
    const FVector Want=(Owner.InverseTransformPosition(Gait.AimAt)-Wrist).GetSafeNormal();
    if (Bore.IsNearlyZero() || Want.IsNearlyZero()) return;
    // The angle from atan2, which unlike acos never leaves its domain.
    const FVector Cross=FVector::CrossProduct(Bore,Want);
    const double Sin=Cross.Size();
    if (Sin<1e-4) return;
    const FVector Axis=Cross/Sin;
    const double Angle=FMath::Min(std::atan2(Sin,FVector::DotProduct(Bore,Want)),1.31)*Weight;
    const TCHAR* Spine[]={TEXT("spine_03"),TEXT("spine_04"),TEXT("spine_05")};
    const float Share[]={.3f,.35f,.35f};
    for (int32 I=0;I<3;++I)
    {
        const FCompactPoseBoneIndex Bone=Find(Spine[I]);
        if (Bone==INDEX_NONE) continue;
        FTransform T=Space.GetComponentSpaceTransform(Bone);
        T.SetRotation(FQuat(Axis,Angle*Share[I])*T.GetRotation());
        Space.SetComponentSpaceTransform(Bone,T);
    }
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space),Pose.Pose);
}

// Feet on uneven ground: the hips drop to the lower foot and each leg bends
// so its ankle keeps the height the stride gives it over the ground there.
void FDniproHeroProxy::Plant(FPoseContext& Pose,double Weight) const
{
    if (Weight<=.003 || (FMath::Abs(FloorZ[0])<.5 && FMath::Abs(FloorZ[1])<.5)) return;
    const FBoneContainer& Bones=Pose.Pose.GetBoneContainer();
    auto Find=[&](const TCHAR* Name)
    {
        const int32 Mesh=Bones.GetPoseBoneIndexForBoneName(FName(Name));
        return Mesh==INDEX_NONE?FCompactPoseBoneIndex(INDEX_NONE):Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
    };
    const TCHAR* Names[2][3]={{TEXT("thigh_l"),TEXT("calf_l"),TEXT("foot_l")},{TEXT("thigh_r"),TEXT("calf_r"),TEXT("foot_r")}};
    const FCompactPoseBoneIndex Hips=Find(TEXT("pelvis"));
    if (Hips==INDEX_NONE) return;
    FCSPose<FCompactPose> Was,Space;
    Was.InitPose(Pose.Pose);
    Space.InitPose(Pose.Pose);
    FTransform Root=Was.GetComponentSpaceTransform(Hips);
    Root.AddToTranslation(FVector(0.,0.,FMath::Min(0.,FMath::Min(FloorZ[0],FloorZ[1]))*Weight));
    Space.SetComponentSpaceTransform(Hips,Root);
    for (int32 Side=0;Side<2;++Side)
    {
        const FCompactPoseBoneIndex A=Find(Names[Side][0]),B=Find(Names[Side][1]),C=Find(Names[Side][2]);
        if (A==INDEX_NONE || B==INDEX_NONE || C==INDEX_NONE) continue;
        FTransform TA=Space.GetComponentSpaceTransform(A),TB=Space.GetComponentSpaceTransform(B),
                   TC=Space.GetComponentSpaceTransform(C);
        const FTransform Foot=Was.GetComponentSpaceTransform(C);
        const FVector Goal=Foot.GetLocation()+FVector(0.,0.,FloorZ[Side]*Weight);
        // The knee keeps bending the way the stride bends it.
        const FVector Mid=(TA.GetLocation()+TC.GetLocation())*.5;
        const FVector Pole=TB.GetLocation()+(TB.GetLocation()-Mid)*3.+FVector(0.,14.,0.);
        AnimationCore::SolveTwoBoneIK(TA,TB,TC,Pole,Goal,false,1.,1.);
        TC.SetRotation(Foot.GetRotation());
        Space.SetComponentSpaceTransform(A,TA);
        Space.SetComponentSpaceTransform(B,TB);
        Space.SetComponentSpaceTransform(C,TC);
    }
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space),Pose.Pose);
}

double FDniproHeroProxy::Chance()
{
    // xorshift, seeded by the body's own tempo so no two blink together.
    if (!Seed) Seed=GetTypeHash(Gait.Rate)*2654435761u^PointerHash(this)|1u;
    Seed^=Seed<<13;
    Seed^=Seed>>17;
    Seed^=Seed<<5;
    return Seed/4294967296.;
}

void FDniproHeroProxy::UpdateFace(double Dt)
{
    const bool Out=Gait.Shut;
    WShut+=((Out?1.:0.)-WShut)*Ease(9,Dt);
    WPain+=((!Out && ((Gait.Hit>=0.f && Gait.Hit<.7f) || Gait.Crouch || Gait.Down)?1.:0.)-WPain)*Ease(11,Dt);
    BlinkTime+=Dt;
    NextBlink-=Dt;
    if (NextBlink<=0.)
    {
        BlinkTime=0;
        // Every two to six seconds, now and then twice in a row.
        NextBlink=Chance()<.14?.32:2.+4.2*Chance();
    }
    NextGlance-=Dt;
    if (NextGlance<=0.)
    {
        const bool Wide=Chance()<.3;
        Glance=FVector2D((Chance()-.5)*(Wide?.62:.2),(Chance()-.47)*(Wide?.24:.09));
        NextGlance=.35+2.6*Chance();
        if (Wide && Chance()<.5) NextBlink=FMath::Min(NextBlink,.05);
    }
    // With something to look at the eyes get there first and hand it over to
    // the neck as it catches up.
    FVector2D Goal=Glance;
    if (Gait.Look)
    {
        const FVector To=Owner.InverseTransformPosition(Gait.LookAt)-FVector(0.,0.,FMath::Lerp(166.,128.,WSeat));
        const double Neck=WLook*(1.-WSeat*.35);
        const double Yaw=std::atan2(-To.X,To.Y)-FMath::Clamp(std::atan2(-LookLocal.X,LookLocal.Y),-1.22,1.22)*Neck;
        const double Pitch=std::atan2(To.Z,FVector2D(To.X,To.Y).Size())-
            FMath::Clamp(std::atan2(LookLocal.Z,FVector2D(LookLocal.X,LookLocal.Y).Size()),-.35,.35)*Neck;
        Goal=FVector2D(FMath::Clamp(Yaw,-.6,.6),FMath::Clamp(Pitch,-.35,.3))+Glance*.18;
    }
    Eyes+=(Goal-Eyes)*Ease(38,Dt);
    // Syllables: the jaw opens and shuts four to seven times a second, with pauses.
    NextSound-=Dt;
    if (NextSound<=0.)
    {
        SpeechGoal=SpeechGoal>.12?.04*Chance():Chance()<.16?0.:.2+.5*Chance();
        NextSound=SpeechGoal>0.?.07+.09*Chance():.3+.6*Chance();
    }
    Speech+=(SpeechGoal-Speech)*Ease(26,Dt);
}

void FDniproHeroProxy::Face(FPoseContext& Pose) const
{
    auto Put=[&Pose](const FName& Name,double Value)
    {
        if (Value>.002) Pose.Curve.Set(Name,float(FMath::Min(1.,Value)));
    };
    auto Both=[&Put](const FName (&Names)[2],double Value) { Put(Names[0],Value); Put(Names[1],Value); };
#define DNIPRO_PAIR(Name) static const FName Name[2]={TEXT("CTRL_expressions_" #Name "L"),TEXT("CTRL_expressions_" #Name "R")}
    DNIPRO_PAIR(eyeBlink); DNIPRO_PAIR(eyeLookLeft); DNIPRO_PAIR(eyeLookRight); DNIPRO_PAIR(eyeLookUp); DNIPRO_PAIR(eyeLookDown);
    DNIPRO_PAIR(eyeSquintInner); DNIPRO_PAIR(browDown); DNIPRO_PAIR(browRaiseIn); DNIPRO_PAIR(mouthStretch); DNIPRO_PAIR(mouthCornerPull);
#undef DNIPRO_PAIR
    static const FName Jaw(TEXT("CTRL_expressions_jawOpen"));
    // Shut in 70 ms, open again in 130.
    const double Blink=BlinkTime<.07?BlinkTime/.07:FMath::Max(0.,1.-(BlinkTime-.09)/.13);
    const double Awake=1.-WShut;
    Both(eyeBlink,FMath::Max(WShut,FMath::Max(Blink*Awake,.55*WPain)));
    const double Side=Eyes.X/.72*Awake,Up=Eyes.Y/.6*Awake;
    Both(eyeLookRight,Side);
    Both(eyeLookLeft,-Side);
    Both(eyeLookUp,Up);
    Both(eyeLookDown,-Up);
    const double Effort=FMath::Clamp((double(Gait.Speed)-3.2)/3.5,0.,1.)*(1.-WSeat);
    // Summer glare, effort and pain narrow the eyes.
    Both(eyeSquintInner,Awake*FMath::Max(.04+.24*Effort,.7*WPain));
    Both(browDown,Awake*FMath::Max(.2*Effort,.75*WPain));
    // At rest a face is never quite blank: a hint of raised brows and a softer mouth.
    const double Calm=Awake*(1.-Effort)*(1.-WPain);
    Both(browRaiseIn,FMath::Max(.14*Calm,Awake*WTalk*.35*Speech));
    Both(mouthStretch,.5*WPain);
    Both(mouthCornerPull,FMath::Max(.11*Calm,Awake*WTalk*.16));
    Put(Jaw,FMath::Max(.12*WShut,FMath::Max(.55*WTalk*Speech,FMath::Max(.24*WPain,Effort*(.13+.05*std::sin(IdleTime*9.))))));
}

// A pose with a NaN in it would hand the renderer endless bounds: fall back
// to the reference pose and say once what the animation was doing.
void FDniproHeroProxy::Guard(FPoseContext& Pose)
{
    // Curves feed the MetaHuman face (RigLogic): a NaN there breaks the head.
    FName Bad=NAME_None;
    Pose.Curve.ForEachElement([&Bad](const UE::Anim::FCurveElement& Element)
    {
        if (!FMath::IsFinite(Element.Value) && Bad.IsNone()) Bad=Element.Name;
    });
    if (!Bad.IsNone())
    {
        if (!Warned)
        {
            Warned=true;
            UE_LOG(LogTemp,Warning,TEXT("DNIPRO_ANIM_NAN curve=%s attack=%.2f move=%d hit=%.2f"),*Bad.ToString(),Gait.Attack,Gait.Move,Gait.Hit);
        }
        Pose.Curve.Empty();
    }
    for (const FCompactPoseBoneIndex I:Pose.Pose.ForEachBoneIndex())
        if (Pose.Pose[I].ContainsNaN())
        {
            if (!Warned)
            {
                Warned=true;
                UE_LOG(LogTemp,Warning,TEXT("DNIPRO_ANIM_NAN bone=%d speed=%.2f want=%.2f dir=%.2f air=%d down=%d aim=%d arms=%d phase=%f heading=%f move=%.2f run=%.2f sprint=%.2f start=%d %.3f stop=%d %.3f turn=%d %.3f break=%d"),
                       I.GetInt(),Gait.Speed,Gait.Want,Gait.Direction,Gait.Air,Gait.Down,Gait.Aim,Gait.Arms,Phase,Heading,
                       Move,Run,Sprint,Start!=nullptr,StartTime,Stop!=nullptr,StopTime,Turning!=nullptr,TurnTime,Break!=nullptr);
            }
            Pose.ResetToRefPose();
            return;
        }
}

// Fit the seated clip to the vehicle: thighs and calves bend so the ankles
// rest on its floor or footboard, upper arms and forearms so the wrists hold
// the wheel or the bars (AnimationCore's two-bone solver, knees forward and
// up, elbows down and out).
void FDniproHeroProxy::Reach(FPoseContext& Pose,double Weight) const
{
    if (Weight<=.003 || !Gait.Fit) return;
    const FBoneContainer& Bones=Pose.Pose.GetBoneContainer();
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose.Pose);
    auto Find=[&](const FString& Name)
    {
        const int32 Mesh=Bones.GetPoseBoneIndexForBoneName(FName(*Name));
        return Mesh==INDEX_NONE?FCompactPoseBoneIndex(INDEX_NONE):Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
    };
    auto Chain=[&](const FString& Upper,const FString& Lower,const FString& End,const FVector& Target,const FVector& Bend)
    {
        const FCompactPoseBoneIndex A=Find(Upper),B=Find(Lower),C=Find(End);
        if (A==INDEX_NONE || B==INDEX_NONE || C==INDEX_NONE) return;
        FTransform TA=Space.GetComponentSpaceTransform(A),TB=Space.GetComponentSpaceTransform(B),
                   TC=Space.GetComponentSpaceTransform(C);
        const FVector Goal=FMath::Lerp(TC.GetLocation(),Target,Weight);
        const FVector Pole=(TA.GetLocation()+Goal)*.5+Bend;
        AnimationCore::SolveTwoBoneIK(TA,TB,TC,Pole,Goal,false,1.,1.);
        Space.SetComponentSpaceTransform(A,TA);
        Space.SetComponentSpaceTransform(B,TB);
        Space.SetComponentSpaceTransform(C,TC);
    };
    // The torso first, for the arms start from it; the head stays level.
    auto Bend=[&](const TCHAR* Name,double Ahead,double Aside)
    {
        const FCompactPoseBoneIndex Bone=Find(Name);
        if (Bone==INDEX_NONE) return;
        FTransform T=Space.GetComponentSpaceTransform(Bone);
        T.SetRotation(FQuat(FVector::XAxisVector,-Ahead*Weight)*FQuat(FVector::YAxisVector,-Aside*Weight)*T.GetRotation());
        Space.SetComponentSpaceTransform(Bone,T);
    };
    for (const TCHAR* Name:{TEXT("spine_01"),TEXT("spine_02"),TEXT("spine_03")}) Bend(Name,Sway.X/3.,Sway.Y/3.);
    Bend(TEXT("neck_01"),-Sway.X*.35,-(Sway.Y+Tilt)*.3);
    Bend(TEXT("head"),-Sway.X*.35,-(Sway.Y+Tilt)*.35);
    for (int32 Side=0;Side<2;++Side)
    {
        const FString S=Side?TEXT("r"):TEXT("l");
        const double Out=Side?-1.:1.;
        Chain(TEXT("thigh_")+S,TEXT("calf_")+S,TEXT("foot_")+S,Gait.Feet[Side],FVector(Out*8.,60.,40.));
        Chain(TEXT("upperarm_")+S,TEXT("lowerarm_")+S,TEXT("hand_")+S,Gait.Hands[Side],FVector(Out*30.,-10.,-40.));
    }
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space),Pose.Pose);
}

// Turn neck and head toward the point of interest, at most 70 degrees aside.
void FDniproHeroProxy::Turn(FPoseContext& Pose,double Weight) const
{
    if (Weight<=.003) return;
    const double Yaw=FMath::Clamp(std::atan2(-LookLocal.X,LookLocal.Y),-1.22,1.22);
    const double Pitch=FMath::Clamp(std::atan2(LookLocal.Z,FVector2D(LookLocal.X,LookLocal.Y).Size()),-.35,.35);
    const FBoneContainer& Bones=Pose.Pose.GetBoneContainer();
    FCSPose<FCompactPose> Space;
    Space.InitPose(Pose.Pose);
    auto Rotate=[&](const TCHAR* Name,double Share)
    {
        const int32 Mesh=Bones.GetPoseBoneIndexForBoneName(FName(Name));
        if (Mesh==INDEX_NONE) return;
        const FCompactPoseBoneIndex Index=Bones.MakeCompactPoseIndex(FMeshPoseBoneIndex(Mesh));
        if (Index==INDEX_NONE) return;
        FTransform T=Space.GetComponentSpaceTransform(Index);
        const FQuat Q=FQuat(FVector::ZAxisVector,Yaw*Share*Weight)*FQuat(FVector::XAxisVector,Pitch*Share*Weight);
        T.SetRotation(Q*T.GetRotation());
        Space.SetComponentSpaceTransform(Index,T);
    };
    Rotate(TEXT("spine_05"),.15);
    Rotate(TEXT("neck_01"),.35);
    Rotate(TEXT("head"),.5);
    FCSPose<FCompactPose>::ConvertComponentPosesToLocalPoses(MoveTemp(Space),Pose.Pose);
}
