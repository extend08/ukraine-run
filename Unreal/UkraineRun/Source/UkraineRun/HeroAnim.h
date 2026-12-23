#pragma once

#include "CoreMinimal.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimInstanceProxy.h"
#include "HeroAnim.generated.h"

class UAnimSequenceBase;

// What the game tells a MetaHuman body each frame. Speeds in metres per second.
struct FDniproGait
{
    float Speed=0.f;          // horizontal ground speed
    float Want=-1.f;          // the speed it is trying to reach (0 stopping; <0 unknown)
    float Brake=6.f;          // its speed decays as exp(-Brake t) once it stops trying
    int32 Style=0;            // 0 the hero's brisk gait, 1 the passers-by's relaxed one
    float Direction=0.f;      // where the body travels relative to its facing (radians, + to its right)
    float Vertical=0.f;       // vertical speed while airborne, up positive
    bool Air=false;           // feet off the ground
    float Seated=0.f;         // 0 standing .. 1 sitting (scooter, car seat)
    int32 Grip=0;             // 0 hands free, 1 scooter bars, 2 steering wheel
    // While seated: where the ankles and wrists must reach, in the body's
    // component space (cm; +Y forward, +X the body's left, +Z up). Left, right.
    bool Fit=false;
    FVector Feet[2]={},Hands[2]={};
    // While seated: how far the torso leans (radians; X forward, Y to its
    // right) and how far the seat itself is tilted to the right, which the
    // head makes up for.
    FVector2D Sway=FVector2D::ZeroVector;
    float Tilt=0.f;
    // On foot: the ground under the left and the right foot over the ground
    // the body stands on (cm), for stairs, kerbs and slopes.
    float Floor[2]={};
    // Fighting (all clips ready-made, played on the upper body over the
    // legs): Arms 0 empty, 1 fists, 2 pistol; Aim raises the pistol, AimPitch
    // -1 down .. 1 up. Attack counts seconds since a move began (<0 none):
    // Move 0 jab, 1 cross, 2 shot, 3 reload. Hit counts seconds since a blow
    // landed on this body (HitHead: in the head). Crouch: cowering.
    int32 Arms=0,Move=0;
    bool Aim=false,HitHead=false,Crouch=false,Talk=false;
    float AimPitch=0.f,Attack=-1.f,Hit=-1.f;
    FVector AimAt=FVector::ZeroVector;   // world point the pistol is raised at (zero: straight ahead)
    bool Down=false;          // knocked over
    bool Shut=false;          // eyes closed (dead or out cold)
    bool Look=false;          // turn the head toward LookAt
    FVector LookAt=FVector::ZeroVector;
    float Rate=1.f;           // personal tempo, so a crowd never walks in step
    // A ready-made loop the whole body plays in place of moving (sitting on
    // a bench); talking and the head turn still layer over it.
    const UAnimSequenceBase* Hold=nullptr;
};

// A ready-made clip and its stride: knots (time in s, phase) where whole
// phases are left-foot plants and halves right-foot plants, measured by
// Tools/gasp_retarget.py into DniproData/gaits.json.
struct FDniproStride
{
    UAnimSequenceBase* Clip=nullptr;
    double Speed=0;            // m/s along its travel
    double Turn=0;             // degrees the root turns over the clip
    TArray<FVector2D> Knots;
    TArray<FVector2D> Path;    // (time s, root path length cm), for distance matching
    TArray<FVector2D> Yaw;     // (time s, root heading deg), for turns on the spot
    bool Valid() const { return Clip && Knots.Num()>=2; }
    bool Ready() const { return Clip!=nullptr; }
    double Distance() const { return Path.Num()?Path.Last().Y:0.; }
    double TimeAtDistance(double Cm) const;
    double DistanceAt(double Time) const;
    double TimeAtYaw(double Degrees) const;   // first time the root has turned that far
    double Length() const;
    // Loops: stride cycles in one play-through, and the time that shows a
    // phase (its whole part picks the cycle).
    double Cycles() const;
    double LoopTime(double Phase) const;
    // One-shots: the phase at a time, and the first time from From on that
    // shows Phase (mod 1).
    double PhaseAt(double Time) const;
    double TimeAfter(double Phase,double From) const;
    // Metres covered in one stride cycle.
    double CycleDistance() const { return Speed*Length()/FMath::Max(1.,Cycles()); }
};

// One way of moving: loops by direction (0 forward, 1 right, 2 back, 3
// left) for walking and jogging, the sprint, starts and stops (walk, jog,
// sprint; the stops planting the left or the right foot first), quarter
// turns on the spot, the idle and its fidgets.
struct FDniproGaitSet
{
    FDniproStride Walks[4],Jogs[4],Sprint,Starts[3],Stops[3][2],TurnLeft,TurnRight;
    UAnimSequenceBase* Idle=nullptr;
    TArray<UAnimSequenceBase*> Breaks;
    bool Valid() const { return Walks[0].Valid() && Jogs[0].Valid() && Idle; }
    double WalkSpeed() const { return Walks[0].Speed; }
    double JogSpeed() const { return Jogs[0].Speed; }
    double SprintSpeed() const { return Sprint.Valid()?Sprint.Speed:Jogs[0].Speed*1.45; }
};

// Clips shared by every MetaHuman body (loaded once by the pawn).
struct FDniproClips
{
    // Locomotion from Epic's Game Animation Sample, when present, in two
    // styles (FDniproGait::Style).
    FDniproGaitSet Styles[2];

    UAnimSequenceBase* Idle=nullptr;
    UAnimSequenceBase* Walk=nullptr;
    UAnimSequenceBase* Run=nullptr;
    UAnimSequenceBase* Jump=nullptr;
    UAnimSequenceBase* Fall=nullptr;
    UAnimSequenceBase* Land=nullptr;
    UAnimSequenceBase* Down=nullptr;
    UAnimSequenceBase* Seat=nullptr;      // seated at the wheel, looped
    UAnimSequenceBase* Jab=nullptr;
    UAnimSequenceBase* Cross=nullptr;
    UAnimSequenceBase* PistolIdle=nullptr;
    UAnimSequenceBase* AimMid=nullptr;
    UAnimSequenceBase* AimUp=nullptr;
    UAnimSequenceBase* AimDown=nullptr;
    UAnimSequenceBase* Shoot=nullptr;
    UAnimSequenceBase* Reload=nullptr;
    UAnimSequenceBase* HitChest=nullptr;
    UAnimSequenceBase* HitHead=nullptr;
    UAnimSequenceBase* Cower=nullptr;
    UAnimSequenceBase* Talk=nullptr;      // standing and talking with the hands
    UAnimSequenceBase* Bench=nullptr;     // sitting on a bench, looped (Game Animation Sample)
    bool Fights() const { return Jab && Cross && PistolIdle && AimMid && AimUp && AimDown && Shoot && Reload &&
                                 HitChest && HitHead && Cower; }
    FVector SeatPelvis=FVector(0,-34.4,54.3);   // its hips off its root on the MetaHuman (cm, component space)
    double WalkSpeed=1.6,RunSpeed=4.6;
    bool Valid() const { return Idle && Walk && Run && Jump && Fall && Land && Down; }
};

// The animation of the hero and the passers-by without an Animation Blueprint:
// ready-made clips (Epic's Game Animation Sample, MetaHuman and Mannequin
// sets, the Quaternius Universal Animation Library) blended by speed and
// direction on a shared stride phase (whole numbers: left-foot plants),
// jump, fall and landing cross-faded, the seated clip fitted to the vehicle
// with the engine's two-bone IK, and the head turned toward a point of
// interest.
struct FDniproHeroProxy : public FAnimInstanceProxy
{
    FDniproHeroProxy()=default;
    explicit FDniproHeroProxy(UAnimInstance* Instance):FAnimInstanceProxy(Instance) {}

    FDniproGait Gait;
    const FDniproClips* Clips=nullptr;

    virtual void PreUpdate(UAnimInstance* Instance,float DeltaSeconds) override;
    virtual void Update(float DeltaSeconds) override;
    virtual bool Evaluate(FPoseContext& Output) override;

private:
    // Stride phase, unbounded: whole numbers are left-foot plants.
    double Phase=0,IdleTime=0,JumpTime=0,FallTime=0,LandTime=10,DownTime=0;
    double Move=0,Run=0,WJump=0,WFall=0,WLand=0,WDown=0,WSeat=0,WLook=0;
    double WArms=0,WAim=0,WCrouch=0,WTalk=0;
    // Game Animation Sample locomotion: the set in use, starts and stops
    // matched to the distance travelled, turns on the spot matched to the
    // angle turned, idle fidgets, and the jump and landing picked by speed.
    const FDniproGaitSet* Set=nullptr;
    const FDniproStride* Start=nullptr;
    const FDniproStride* Stop=nullptr;
    const FDniproStride* Turning=nullptr;
    const UAnimSequenceBase* Break=nullptr;
    double StartTime=0,StartDistance=0,StartBase=0,StopTime=0,StopBase=0,WStart=0,WStop=0,Sprint=0,Heading=0;
    double WTurn=0,TurnTime=0,TurnAngle=0,StillTime=0,StandTime=0,BreakTime=0,WBreak=0,NextBreak=9;
    double LastYaw=0,YawRate=0;
    bool HaveYaw=false;
    int32 Breaks=0;
    void UpdateStrides(double Dt,double Speed);
    bool Strides(FPoseContext& Base,FPoseContext& Step,FPoseContext& Mix);
    void Travel(const FDniproStride* Loops,FPoseContext& Into,FPoseContext& Scratch,FPoseContext& Mix);
    double CycleDistance() const;
    void Aim(FPoseContext& Pose,double Weight) const;
    void Guard(FPoseContext& Pose);
    bool Warned=false;
    // Upper-body weight per compact bone: 1 from spine_01 up, 0 for the legs.
    TArray<float> Upper,Neckless;
    void Layer(FPoseContext& Base,const FPoseContext& Over,double Weight,bool Whole,bool Head=true) const;
    double FloorZ[2]={},Tilt=0;
    FVector2D Sway=FVector2D::ZeroVector;
    void Plant(FPoseContext& Pose,double Weight) const;
    bool WasAir=false;
    FVector LookLocal=FVector(0.,1.,0.);
    // The living face, fed to the MetaHuman's RigLogic as pose curves:
    // blinks, eyes that jump ahead of the head, breath, speech and pain.
    void UpdateFace(double Dt);
    void Face(FPoseContext& Pose) const;
    double Chance();
    uint32 Seed=0;
    double NextBlink=1.5,BlinkTime=1.,NextGlance=.5,WShut=0,WPain=0,Speech=0,SpeechGoal=0,NextSound=0;
    FVector2D Glance=FVector2D::ZeroVector,Eyes=FVector2D::ZeroVector;
    FTransform Owner=FTransform::Identity;
    void Sample(const UAnimSequenceBase* Clip,double Time,FPoseContext& Into) const;
    void Reach(FPoseContext& Pose,double Weight) const;
    void Turn(FPoseContext& Pose,double Weight) const;
};

UCLASS(Transient,NotBlueprintable)
class UDniproHeroAnim : public UAnimInstance
{
    GENERATED_BODY()
public:
    FDniproGait Gait;
    const FDniproClips* Clips=nullptr;

protected:
    virtual FAnimInstanceProxy* CreateAnimInstanceProxy() override { return new FDniproHeroProxy(this); }
    virtual void DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) override { delete Proxy; }
    friend struct FDniproHeroProxy;
};
