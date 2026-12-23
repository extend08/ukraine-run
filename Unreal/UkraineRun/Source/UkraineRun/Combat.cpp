// Fights on foot: fists and a Makarov PM, damage, ragdolls and panic.
// Every move is a ready-made clip (Quaternius Universal Animation Library,
// CC0, retargeted onto the MetaHumans) played by HeroAnim over the legs; the
// dead fall as engine ragdolls on each MetaHuman's own physics asset, and a
// blow that does not kill bends the upper body through the engine's
// physical animation before the clip takes it back.
#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "HeroAnim.h"
#include "StreetLife.h"
#include "ArcadeFX.h"
#include "CityAudio.h"
#include "Components/BoxComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "PhysicsEngine/PhysicalAnimationComponent.h"
#include "ProceduralMeshComponent.h"
#include "GameFramework/Actor.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "Misc/FileHelper.h"
#include <cmath>

namespace DniproCombat
{
constexpr int32 Magazine=8;
constexpr double ShotGap=.2,PunchGap=.5,ReloadTime=1.6,PunchLands=.22,FlinchTime=.55;
// Height and radius of a passer-by, a dog and a cat, metres.
double Height(const FNeighbour& N) { return N.Species==0?1.78*N.Scale:N.Species==1?.62:.3; }
double Radius(const FNeighbour& N) { return N.Species==0?.27:N.Species==1?.22:.14; }
FVector2D Flat(const FVector& V) { return FVector2D(V.Y*.01+1120.,V.X*.01+1120.); }
FVector Planar(FVector2D V) { return FVector(V.Y,V.X,0.); }
FRandomStream Dice(20101);
// Where the pistol model's grip centre sits in the right hand: the share of
// the way from the wrist to the middle knuckle, then cm into the palm and
// toward the little finger. -DniproGrip=along,in,down overrides them.
double GripAlong=.55,GripIn=2.6,GripDown=.8;
}

void ADniproPawn::LoadWeapons()
{
    using namespace DniproCombat;
    FString Grip;
    if (FParse::Value(FCommandLine::Get(),TEXT("DniproGrip="),Grip))
    {
        TArray<FString> Parts;
        Grip.ParseIntoArray(Parts,TEXT(","));
        if (Parts.Num()==3) { GripAlong=FCString::Atod(*Parts[0]); GripIn=FCString::Atod(*Parts[1]); GripDown=FCString::Atod(*Parts[2]); }
    }
    Pistol=City->Model(TEXT("Models/pm.dmesh"));
    if (Pistol)
    {
        Pistol->SetVisibility(false);
        Pistol->SetCastShadow(true);
    }
    if (const auto Meta=DniproSpace::Read(TEXT("Models/pm.json")))
    {
        const auto& M=Meta->GetArrayField(TEXT("muzzle"));
        if (M.Num()==3) MuzzleLocal=FVector(M[0]->AsNumber(),M[1]->AsNumber(),M[2]->AsNumber());
    }
}

// Q swaps fists and the pistol, the left button punches or fires, the right
// button raises the pistol to the eye. He turns to where he aims or strikes.
void ADniproPawn::Combat(APlayerController* PC,double Dt)
{
    using namespace DniproCombat;
    auto& Sim=State.Sim;
    const bool OnFoot=Active<0 && !State.Studio && PlayerBody.Avatar;
    Swing=Swing<0.?Swing:Swing+Dt;
    HeroHit=HeroHit<0.?HeroHit:(HeroHit+Dt>1.2?-1.:HeroHit+Dt);
    ShotWait=FMath::Max(0.,ShotWait-Dt);
    Calm+=Dt;
    if (Calm>6. && State.Health<100.f) State.Health=FMath::Min(100.f,State.Health+float(6.*Dt));
    if (State.Reloading>0.f)
    {
        State.Reloading=FMath::Max(0.f,State.Reloading-float(Dt));
        if (State.Reloading<=0.f) State.Rounds=Magazine;
    }
    if (!OnFoot || !PC)
    {
        State.Aiming=Aiming=false;
        Sim.strafe=false;
        AttackHeld=false;
        return;
    }
    if (PC->WasInputKeyJustPressed(EKeys::Q))
    {
        State.Weapon=1-State.Weapon;
        Swing=-1.;
        Notify(State.Weapon?TEXT("Пістолет Макарова"):TEXT("Кулаки"),1.2f);
    }
    Aiming=State.Weapon==1 && PC->IsInputKeyDown(EKeys::RightMouseButton) && Stagger<=0.;
    State.Aiming=Aiming;
    // Aiming keeps the body on the sights: he steps sideways and backwards.
    Sim.strafe=Aiming;
    const bool Press=PC->IsInputKeyDown(EKeys::LeftMouseButton);
    const bool Tap=Press && !AttackHeld;
    AttackHeld=Press;
    if (Stagger>0.) return;
    if (Aiming || (Swing>=0. && Swing<.45))
    {
        // Face the camera's way while aiming or striking.
        const double Turn=FMath::UnwindRadians(Sim.eye-Sim.yaw);
        Sim.yaw=FMath::UnwindRadians(Sim.yaw+Turn*(1.-std::exp(-16.*Dt)));
    }
    if (State.Weapon==0)
    {
        if (Tap && (Swing<0. || Swing>PunchGap))
        {
            HeroMove=HeroMove==0?1:0;
            Swing=0.;
            Landed=false;
        }
        if (Swing>=PunchLands && !Landed)
        {
            Landed=true;
            Strike();
        }
        if (Swing>1.1) Swing=-1.;
        return;
    }
    if (State.Reloading>0.f) return;
    if (State.Rounds<=0)
    {
        State.Reloading=float(ReloadTime);
        HeroMove=3;
        Swing=0.;
        return;
    }
    if (Tap && ShotWait<=0.)
    {
        ShotWait=ShotGap;
        HeroMove=2;
        Swing=0.;
        Fire();
    }
    if (Swing>1.7) Swing=-1.;
}

// The pistol in his right hand: along the forearm when held low, along the
// line of sight when raised.
void ADniproPawn::PlaceWeapon()
{
    using namespace DniproCombat;
    if (!Pistol) return;
    auto* Body=PlayerBody.Body;
    const bool Shown=Body && Active<0 && State.Weapon==1 && !CameraPose.hide && PlayerBody.Active;
    Pistol->SetVisibility(Shown);
    if (!Shown) return;
    // The grip in the right palm, read off the hand's own bones whatever the
    // clip does: the barrel from the wrist toward the middle knuckle (the
    // line HeroAnim's Aim turns onto the target), the top of the slide
    // toward the index knuckle, the grip pressed into the palm on the side
    // the fingers curl to.
    const FVector Wrist=Body->GetSocketLocation(TEXT("hand_r"));
    const FVector Knuckle=Body->GetSocketLocation(TEXT("middle_01_r"));
    const FVector Index=Body->GetSocketLocation(TEXT("index_01_r"));
    const FVector Little=Body->GetSocketLocation(TEXT("pinky_01_r"));
    const FVector Curl=Body->GetSocketLocation(TEXT("middle_02_r"));
    const FVector Bore=(Knuckle-Wrist).GetSafeNormal();
    if (Bore.IsNearlyZero()) return;
    FVector Up=Index-Little;
    Up=(Up-Bore*FVector::DotProduct(Up,Bore)).GetSafeNormal();
    if (Up.IsNearlyZero()) Up=FVector::UpVector;
    FVector Palm=FVector::CrossProduct(Up,Bore);
    if (FVector::DotProduct(Curl-Knuckle,Palm)<0.) Palm=-Palm;
    const double Span=(Knuckle-Wrist).Size();
    Pistol->SetWorldLocationAndRotation(Wrist+Bore*(Span*GripAlong)+Palm*GripIn-Up*GripDown,
                                       FRotationMatrix::MakeFromXZ(Bore,Up).Rotator());
}

// A punch lands on whoever stands closest in front of him.
void ADniproPawn::Strike()
{
    using namespace DniproCombat;
    const auto& Sim=State.Sim;
    const FVector2D Here(Sim.x,Sim.y),Facing(std::sin(Sim.yaw),std::cos(Sim.yaw));
    FNeighbour* Best=nullptr;
    double Near=1.35;
    for (auto& N:Neighbours)
    {
        if (!N.Active || N.Dead) continue;
        const FVector2D Off=N.At-Here;
        const double D=Off.Size()-Radius(N)*.5;
        if (D<Near && FVector2D::DotProduct(Off.GetSafeNormal(),Facing)>.45) { Near=D; Best=&N; }
    }
    CityAudio->Thud(DniproSpace::Location(Sim.x,Sim.y,FootZ+1.3),.2f);
    if (!Best) return;
    auto& N=*Best;
    const double Ground=City->GroundAt(FVector2D(DniproSpace::Location(N.At.X,N.At.Y)))*.01;
    const double Top=Height(N);
    const bool Head=N.Species==0;
    const FVector Point=DniproSpace::Location(N.At.X,N.At.Y,Ground+(N.Species==0?Top*.88:Top*.7));
    const FVector Push=Planar(Facing)*(HeroMove==1?260.:170.)+FVector(0,0,40);
    CityAudio->Thud(Point,HeroMove==1?.9f:.6f);
    Damage(N,HeroMove==1?24.:15.,Point,Push,Head,false);
    Alarm(N.At,13.,2);
}

// A shot down the line of sight: the first body it meets, else the wall.
void ADniproPawn::Fire()
{
    using namespace DniproCombat;
    --State.Rounds;
    const auto& C=CameraPose;
    const FVector Eye=DniproSpace::Location(C.x,C.y,C.height);
    const FVector Dir=FRotator(FMath::RadiansToDegrees(C.pitch),FMath::RadiansToDegrees(C.yaw),0).Vector();
    const FVector Muzzle=Pistol?Pistol->GetComponentTransform().TransformPosition(MuzzleLocal):Eye;
    Effects->Muzzle(Muzzle,Dir);
    CityAudio->Gunshot(Muzzle,true);
    Shake=FMath::Max(Shake,.12);
    State.Feedback=.12f;
    const auto& Sim=State.Sim;
    const FVector2D Here(Sim.x,Sim.y),Aim=FVector2D(Dir.Y,Dir.X).GetSafeNormal();
    FNeighbour* Best=nullptr;
    double BestT=9000.;
    FVector Point;
    for (auto& N:Neighbours)
    {
        if (!N.Active || N.Dead) continue;
        // Only what lies ahead of him, not between him and the camera.
        if (FVector2D::DotProduct(N.At-Here,Aim)<.25) continue;
        const FVector Foot=DniproSpace::Location(N.At.X,N.At.Y)+
                           FVector(0,0,City->GroundAt(FVector2D(DniproSpace::Location(N.At.X,N.At.Y))));
        const double R=Radius(N)*100.,H=Height(N)*100.;
        // The line against an upright cylinder round the body.
        const FVector2D O(Eye.X-Foot.X,Eye.Y-Foot.Y),D(Dir.X,Dir.Y);
        const double A=D.SizeSquared(),B=2.*FVector2D::DotProduct(O,D),Cq=O.SizeSquared()-R*R;
        const double Disc=B*B-4.*A*Cq;
        if (A<1e-9 || Disc<0.) continue;
        for (const double T:{(-B-std::sqrt(Disc))/(2.*A),(-B+std::sqrt(Disc))/(2.*A)})
        {
            const double Z=Eye.Z+Dir.Z*T-Foot.Z;
            if (T>0. && T<BestT && Z>0. && Z<H)
            {
                // A wall between him and the body stops the bullet.
                const FVector2D Target=Flat(Eye+Dir*T);
                bool Clear=true;
                for (int32 K=1;K<12 && Clear;++K)
                {
                    const auto P=Here+(Target-Here)*(K/12.);
                    Clear=!Walls.blocked(P.X,P.Y,.05,false);
                }
                if (!Clear) break;
                BestT=T;
                Best=&N;
                Point=Eye+Dir*T;
                break;
            }
        }
    }
    Alarm(Here,60.,1);
    // Whatever the bullet meets first: a person, a facade, a car, the ground.
    FVector At,Normal;
    const double Reach=Best?BestT:9000.;
    if (!Best || DamageSurface(Eye,Dir,5.f,float(Reach),&At,&Normal))
    {
        if (Best && (At-Eye).Size()<BestT) Best=nullptr;
        if (!Best)
        {
            FVector CarAt,CarNormal;
            const double Wall=Normal.IsNearlyZero()?9000.:(At-Eye).Size();
            if (ShootVehicles(Eye,Dir,Wall,CarAt,CarNormal))
            {
                UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT car at %s"),*CarAt.ToString());
                Effects->Impact(CarAt,CarNormal,Dir,1);
                Effects->Tracer(Muzzle,CarAt);
                CityAudio->DebrisAudio(CarAt,.35f);
                return;
            }
            if (!Normal.IsNearlyZero())
            {
                UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT wall at %s"),*At.ToString());
                Effects->Impact(At,Normal,Dir,0);
                Effects->Tracer(Muzzle,At);
                return;
            }
            // Down into the street: asphalt or bare earth.
            if (Dir.Z<-.01)
            {
                // Ground height under the eye, then under the first guess.
                double T=(Eye.Z-City->GroundAt(FVector2D(Eye.X,Eye.Y)))/-Dir.Z;
                const FVector Guess=Eye+Dir*T;
                T=(Eye.Z-City->GroundAt(FVector2D(Guess.X,Guess.Y)))/-Dir.Z;
                if (T>0. && T<9000.)
                {
                    const FVector Spot=Eye+Dir*T;
                    const float Loose=Terrain(Flat(Spot));
                    UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT ground at %s loose=%.2f"),*Spot.ToString(),Loose);
                    Effects->Impact(Spot,FVector::UpVector,Dir,Loose>.5f?4:0,Loose>.5f?1.4f:1.f);
                    Effects->RubbleImpact(Spot,Loose>.5f?.16f:.08f);
                    Effects->Tracer(Muzzle,Spot);
                    return;
                }
            }
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT air muzzle=%s dir=%s"),*Muzzle.ToString(),*Dir.ToString());
            Effects->Tracer(Muzzle,Eye+Dir*9000.);
            return;
        }
    }
    auto& N=*Best;
    Effects->Tracer(Muzzle,Point);
    const FVector Foot=DniproSpace::Location(N.At.X,N.At.Y)+
                       FVector(0,0,City->GroundAt(FVector2D(DniproSpace::Location(N.At.X,N.At.Y))));
    const double Rise=(Point.Z-Foot.Z)/(Height(N)*100.);
    const bool Head=N.Species==0 && Rise>.86;
    const double Hurt=N.Species?70.:Head?140.:Rise>.45?46.:28.;
    Effects->Blood(Point,-Dir,Head?1.f:.6f);
    Damage(N,Hurt,Point,Dir*(Head?380.:300.)+FVector(0,0,60.),Head,true);
}

void ADniproPawn::Damage(FNeighbour& N,double Amount,FVector Point,FVector Push,bool Head,bool Shot)
{
    using namespace DniproCombat;
    if (N.Dead) return;
    N.Health-=Amount;
    N.Threat=FVector2D(State.Sim.x,State.Sim.y);
    if (!Shot) Effects->Blood(Point,Push.GetSafeNormal(),.15f);
    if (N.Health<=0.)
    {
        Kill(N,Point,Push);
        return;
    }
    N.Hit=0.;
    N.HitHead=Head;
    Flinch(N,Point,Push);
    // A hard blow knocks them down; they get up and run, or come at him.
    if (Shot || Amount>=24. || N.Health<35.)
    {
        if (Dice.FRand()<(Shot?.8f:.45f))
        {
            N.Stumble=StreetLife::FallTime*.8;
            N.Recover=N.Stumble+1.2;
            N.Push=FVector2D(Push.Y,Push.X).GetSafeNormal()*(Shot?1.2:1.9);
            N.Lean=Dice.FRand()<.5f?-1.:1.;
        }
    }
    const bool Brave=N.Species==1 ? Dice.FRand()<.65f : N.Species==0 && N.Health>45. && Dice.FRand()<(Shot?.08f:.45f);
    N.Mood=Brave?2:1;
    N.MoodTime=0.;
    if (!Brave)
    {
        const FVector2D Away=(N.At-N.Threat).GetSafeNormal();
        N.From=N.At;
        N.To=N.At+(Away.IsNearlyZero()?FVector2D(1,0):Away)*30.;
        N.Flee=Dice.FRandRange(8.f,13.f);
        N.Rest=0.;
    }
}

void ADniproPawn::Kill(FNeighbour& N,FVector Point,FVector Push)
{
    N.Dead=true;
    N.Health=0.;
    if (auto* Anim=N.Body?Cast<UDniproHeroAnim>(N.Body->GetAnimInstance()):nullptr) Anim->Gait.Shut=true;
    N.Mood=0;
    N.Flee=0.;
    N.Pace=0.;
    ++State.Kills;
    if (N.Body && N.Avatar) Ragdoll(N,Point,Push);
    else
    {
        // The pets fold where they fall and stay down.
        N.Stumble=StreetLife::FallTime*.5;
        N.Lean=Push.Y>0.?1.:-1.;
    }
    Alarm(N.At,22.,3);
}

// Hand the body to the physics engine: its own physics asset, the ground
// under it, the blow that killed it.
void ADniproPawn::Ragdoll(FNeighbour& N,FVector Point,FVector Push)
{
    auto* Body=N.Body;
    if (N.Physics) N.Physics->SetStrengthMultiplyer(0.f);
    N.Avatar->SetActorEnableCollision(true);
    Body->SetCollisionObjectType(ECC_PhysicsBody);
    Body->SetCollisionResponseToAllChannels(ECR_Ignore);
    Body->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
    Body->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
    Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    if (!N.Floor)
    {
        // The district has no physics floor of its own here: a slab under
        // the body at the height of the ground.
        N.Floor=NewObject<UBoxComponent>(N.Avatar,NAME_None,RF_Transient);
        N.Floor->InitBoxExtent(FVector(260,260,40));
        N.Floor->SetCollisionObjectType(ECC_WorldStatic);
        N.Floor->SetCollisionResponseToAllChannels(ECR_Ignore);
        N.Floor->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
        N.Floor->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        N.Floor->SetCanEverAffectNavigation(false);
        N.Floor->RegisterComponent();
    }
    const FVector Ground=DniproSpace::Location(N.At.X,N.At.Y)+
        FVector(0,0,City->GroundAt(FVector2D(DniproSpace::Location(N.At.X,N.At.Y))));
    N.Floor->SetWorldLocation(Ground-FVector(0,0,40));
    Body->SetAllBodiesSimulatePhysics(true);
    Body->SetSimulatePhysics(true);
    Body->WakeAllRigidBodies();
    Body->AddImpulse(Push*.35,NAME_None,true);
    Body->AddImpulseAtLocation(Push*2.4,Point,Body->FindClosestBone(Point));
}

void ADniproPawn::Revive(FNeighbour& N)
{
    if (N.Floor) { N.Floor->DestroyComponent(); N.Floor=nullptr; }
    if (N.Dead && N.Body && N.Avatar)
    {
        auto* Body=N.Body;
        Body->SetSimulatePhysics(false);
        Body->SetAllBodiesSimulatePhysics(false);
        Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Body->AttachToComponent(N.Avatar->GetRootComponent(),FAttachmentTransformRules::KeepWorldTransform);
        Body->SetRelativeTransform(N.BodyRelative);
        N.Avatar->SetActorEnableCollision(false);
    }
    N.Dead=false;
    N.Health=100.;
    N.Mood=0;
    N.MoodTime=0.;
    N.Hit=N.Swing=N.Flinch=-1.;
}

// A blow that does not kill: the upper body goes to physics driven toward
// the animated pose, takes the push, and blends back over half a second.
void ADniproPawn::Flinch(FNeighbour& N,FVector Point,FVector Push)
{
    if (!N.Body || !N.Avatar) return;
    if (!N.Physics)
    {
        N.Physics=NewObject<UPhysicalAnimationComponent>(N.Avatar,NAME_None,RF_Transient);
        N.Physics->RegisterComponent();
        N.Physics->SetSkeletalMeshComponent(N.Body);
        FPhysicalAnimationData Drive;
        Drive.bIsLocalSimulation=true;
        Drive.OrientationStrength=900.f;
        Drive.AngularVelocityStrength=90.f;
        Drive.PositionStrength=900.f;
        Drive.VelocityStrength=90.f;
        N.Physics->ApplyPhysicalAnimationSettingsBelow(TEXT("spine_01"),Drive,false);
    }
    N.Physics->SetStrengthMultiplyer(1.f);
    N.Avatar->SetActorEnableCollision(true);
    N.Body->SetCollisionObjectType(ECC_PhysicsBody);
    N.Body->SetCollisionResponseToAllChannels(ECR_Ignore);
    N.Body->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    N.Body->SetAllBodiesBelowSimulatePhysics(TEXT("spine_01"),true,false);
    N.Body->SetAllBodiesBelowPhysicsBlendWeight(TEXT("spine_01"),1.f,false,false);
    N.Body->AddImpulseAtLocation(Push*1.6,Point,N.Body->FindClosestBone(Point));
    N.Flinch=0.;
}

// Word spreads: a shot carries far, a fight and a body less. People run or
// crouch, dogs may come for him, cats bolt.
void ADniproPawn::Alarm(FVector2D At,double Radius,int32 Kind)
{
    using namespace DniproCombat;
    const FVector2D Hero(State.Sim.x,State.Sim.y);
    for (auto& N:Neighbours)
    {
        if (!N.Active || N.Dead || N.Mood==2) continue;
        const double D=(N.At-At).Size();
        if (D>Radius) continue;
        if (Kind==2 && Dice.FRand()<.45f) continue;
        N.Threat=Hero;
        N.MoodTime=0.;
        if (N.Species==1 && D<20. && Dice.FRand()<.3f) { N.Mood=2; continue; }
        if (N.Species==0 && Kind==1 && D<25. && Dice.FRand()<.2f)
        {
            N.Mood=3;
            N.Rest=Dice.FRandRange(4.f,7.f);
            continue;
        }
        N.Mood=1;
        const FVector2D Away=(N.At-Hero).GetSafeNormal();
        N.From=N.At;
        N.To=N.At+(Away.IsNearlyZero()?FVector2D(0,1):Away)*30.;
        N.Flee=Dice.FRandRange(7.f,12.f);
        N.Rest=0.;
    }
}

void ADniproPawn::HurtHero(double Amount,FVector2D From)
{
    State.Health-=float(Amount);
    Calm=0.;
    HeroHit=0.;
    Shake=FMath::Max(Shake,.22);
    CityAudio->Thud(DniproSpace::Location(State.Sim.x,State.Sim.y,FootZ+1.4),.7f);
    if (State.Health>0.f) return;
    // Knocked out: he lies a moment, the attackers lose interest.
    State.Health=35.f;
    Stagger=2.6;
    Notify(TEXT("Тебе відгамселили"),2.f);
    for (auto& N:Neighbours) if (N.Mood==2) { N.Mood=1; N.Flee=4.; }
}

// A car or a van at speed: the body flies, and dies if it was fast enough.
bool ADniproPawn::CarHit(FNeighbour& N,double Speed,FVector2D Motion)
{
    if (N.Dead || Speed<7.5) return false;
    const double Hurt=(Speed-6.)*13.;
    const FVector Point=DniproSpace::Location(N.At.X,N.At.Y,
        City->GroundAt(FVector2D(DniproSpace::Location(N.At.X,N.At.Y)))*.01+.95);
    const FVector Push=FVector(Motion.Y,Motion.X,0.)*(Speed*100.*.55)+FVector(0,0,Speed*28.);
    CityAudio->Thud(Point,1.f);
    N.Health-=Hurt;
    if (N.Health>0.) return false;
    Kill(N,Point,Push);
    return true;
}

// The NPC side of a fight. True when the brawl or a death took this
// neighbour's turn; fleeing is left to the ordinary walking code.
bool ADniproPawn::Behave(FNeighbour& N,double Dt,const FVector2D& Here)
{
    using namespace DniproCombat;
    if (N.Hit>=0.) N.Hit=N.Hit+Dt>1.2?-1.:N.Hit+Dt;
    if (N.Flinch>=0. && N.Body)
    {
        N.Flinch+=Dt;
        const float Blend=float(FMath::Clamp(1.-N.Flinch/FlinchTime,0.,1.));
        if (N.Dead) N.Flinch=-1.;
        else if (Blend<=0.f)
        {
            N.Body->SetAllBodiesBelowSimulatePhysics(TEXT("spine_01"),false,false);
            N.Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            N.Avatar->SetActorEnableCollision(false);
            N.Flinch=-1.;
        }
        else N.Body->SetAllBodiesBelowPhysicsBlendWeight(TEXT("spine_01"),Blend,false,false);
    }
    if (N.Dead)
    {
        if (!N.Body) StreetLife::Pose(N,Elapsed);
        return true;
    }
    N.MoodTime+=Dt;
    if (N.Mood==3)
    {
        if (N.MoodTime>N.Rest+.1 || N.MoodTime>8.)
        {
            N.Mood=1;
            const FVector2D Away=(N.At-N.Threat).GetSafeNormal();
            N.From=N.At;
            N.To=N.At+(Away.IsNearlyZero()?FVector2D(0,1):Away)*30.;
            N.Flee=8.;
            N.Rest=0.;
            return false;
        }
        StreetLife::Advance(N,0.,0.,Dt);
        StreetLife::Pose(N,Elapsed);
        return true;
    }
    if (N.Mood==1 && N.Flee<=0.) N.Mood=0;
    if (N.Mood!=2 || N.Stumble>0.) return false;
    // Fighting him: close in, then swing (a dog lunges and bites).
    const bool OnFoot=Active<0;
    const double Away=(Here-N.At).Size();
    if (!OnFoot || Away>25. || N.MoodTime>16.)
    {
        N.Mood=1;
        N.Flee=3.;
        return false;
    }
    const FVector2D Dir=(Here-N.At).GetSafeNormal();
    const double Turn=FMath::UnwindRadians(std::atan2(Dir.X,Dir.Y)-N.Heading);
    N.Heading+=FMath::Clamp(Turn,-6.*Dt,6.*Dt);
    const double Reach=N.Species==1?.7:.85;
    double Step=0.;
    if (Away>Reach)
    {
        Step=FMath::Min(Away-Reach,(N.Species==1?5.5:Away>3.?4.2:1.7)*Dt);
        const auto P=N.At+Dir*Step;
        if (!Busy(P.X,P.Y,.25,Active)) N.At=P; else Step=0.;
    }
    if (N.Swing>=0.) N.Swing+=Dt;
    if (Away<=Reach+.15 && (N.Swing<0. || N.Swing>1.1))
    {
        N.Swing=0.;
        N.Landed=false;
        ++N.Moves;
    }
    if (N.Swing>=PunchLands && !N.Landed)
    {
        N.Landed=true;
        if ((Here-N.At).Size()<Reach+.35 && Stagger<=0.)
            HurtHero(N.Species==1?7.:Dice.FRandRange(8.f,13.f),N.At);
    }
    if (N.Swing>1.1) N.Swing=-1.;
    StreetLife::Advance(N,Step,Away>3.?1.:0.,Dt);
    StreetLife::Pose(N,Elapsed);
    return true;
}
