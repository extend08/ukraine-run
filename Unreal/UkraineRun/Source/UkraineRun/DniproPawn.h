#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Pawn.h"
#include "DniproGPS.h"
#include "DniproState.h"
#include "DniproPawn.generated.h"

class UArcadeFX;
class UStreetRadio;
class UCityAudio;
class UBoxComponent;
class URideSound;
class ADniproDistrict;
class UProceduralMeshComponent;

struct FDniproStreet
{
    FVector2D A,Axis;
    double Length,Width,Loose;
};
struct FNeighbour
{
    TArray<UProceduralMeshComponent*> Parts;
    TArray<FVector> Pivots;
    FVector2D From,To,At;
    int32 Species=0;
    double Rest=0,Heading=0,Phase=0,Rate=0,Stride=0;
    FVector2D Push=FVector2D::ZeroVector;
    double Run=0,Stumble=0,Recover=0,Flee=0,Lean=1,Scale=1;
    double Pace=0; // ground speed in m/s, for the MetaHuman animator
    bool Jogger=false;
    // A MetaHuman standing in for the jointed body (people only, when built).
    class AActor* Avatar=nullptr;
    class USkeletalMeshComponent* Body=nullptr;
    double BodyYaw=0;
    int32 Clip=-1;
    TArray<class UPrimitiveComponent*> Shoes;
    static void Frame(FNeighbour& N,FVector2D Point,double Facing,double Cycle,double Running,double Seconds);
    bool Active=false;
    // Fights (Combat.cpp). Health 0..100; the dead lie as ragdolls (the pets
    // where they fell). Mood 0 calm, 1 flee, 2 fight the hero, 3 cower;
    // Threat is where the trouble is. Hit and Swing count seconds since a
    // blow landed on them and since they began a punch (<0: none).
    double Health=100,MoodTime=0,Hit=-1,Swing=-1,Flinch=-1;
    int32 Mood=0,Moves=0;
    bool Dead=false,HitHead=false,Landed=false;
    FVector2D Threat=FVector2D::ZeroVector;
    FTransform BodyRelative=FTransform::Identity;
    class UPhysicalAnimationComponent* Physics=nullptr;
    class UBoxComponent* Floor=nullptr;
};
struct FSetPiece
{
    UProceduralMeshComponent* Mesh=nullptr;
    FVector Pivot=FVector::ZeroVector;
    FVector Kick=FVector::ZeroVector,Spin=FVector::ZeroVector;
    double Delay=0,Area=0,PreviousDown=0;
    bool Glass=false,Anchored=false,Released=false,Sounded=false;
    FString Kind;
};
struct FFrontage
{
    UProceduralMeshComponent* Whole=nullptr;
    TArray<FSetPiece> Pieces;
    FString SplitFile;
    float DustTimer=0,GlassTimer=0;
    FBox2D Base=FBox2D(ForceInit);
    FVector2D Center;
    double Height=0,Age=-1;
    TArray<UProceduralMeshComponent*> Mannequin;
};
struct FDniproVehicle
{
    UProceduralMeshComponent* Body=nullptr;
    FString Name;
    FVector2D Position=FVector2D::ZeroVector;
    double Heading=0,Width=.68,Length=1.68,Height=.112;
    TSharedPtr<struct FDniproPanels> Panels;
    // From fleet.json, in the model's centimetres (+X front, +Y right, +Z up):
    // the vertex runs of each wheel (wheel, section, first vertex, count),
    // the wheel hubs, and the driver's hip point, heel (x, z) and hands
    // (x, z, half the span between them).
    TArray<FIntVector4> WheelSpans;
    FVector WheelHubs[4]={};
    FVector SeatHip=FVector::ZeroVector,SeatGrip=FVector::ZeroVector;
    FVector2D SeatHeel=FVector2D::ZeroVector;
    FVector2D Velocity=FVector2D::ZeroVector;
    FVector Contact=FVector::ZeroVector;
    double Spin=0,Damage=0,ImpactWait=0,Pitch=0,Roll=0,PitchRate=0,RollRate=0;
    double WheelAngle=0,RearAngle=0,LastSpeed=0,BrakeTime=0;
    // Suspension: the body's height over its rest (cm) and each wheel's
    // over V.Height (front left, front right, rear left, rear right).
    double Heave=0,HeaveRate=0,Ride[4]={};
    // The scooter: 0 on its side stand or the rider's foot, 1 balanced upright.
    double Upright=0;
    double VentDelay=0;
    bool WallHit=false;
};

struct FDniproTransit
{
    FDniproVehicle Vehicle;
    TArray<FVector2D> Track;
    TArray<double> Distances;
    double Offset=0,Rate=0;
    FVector2D Sample(double D) const;
    void Update(double Time);
};

UCLASS()
class UKRAINERUN_API ADniproPawn : public APawn
{
    GENERATED_BODY()
public:
    ADniproPawn();
    FDniproState State;
    virtual void BeginPlay() override;
    virtual void Tick(float DeltaSeconds) override;
    virtual void CalcCamera(float DeltaTime,FMinimalViewInfo& OutResult) override;
private:
    UPROPERTY(Transient)
    TObjectPtr<ADniproDistrict> City;
    UPROPERTY(Transient)
    TObjectPtr<UArcadeFX> Effects;
    UPROPERTY(Transient)
    TObjectPtr<URideSound> Soundscape;
    UPROPERTY(Transient)
    TObjectPtr<UCityAudio> CityAudio;
    UPROPERTY(Transient)
    TObjectPtr<UStreetRadio> Radio;
    UPROPERTY(Transient)
    TObjectPtr<UBoxComponent> StudioFloor;
    bool RadioEnabled=true;
    void AudioPrefs(bool Save);
    void AudioStatus();
    int32 BreakFrame=-1,TestShop=0;
    void ValidateSet();
    int32 TownTick=-1;
    void ValidateTowns(APlayerController* PC);
    void RenderSound(bool Finish);
    TArray<FDniproStreet> Streets;
    TArray<FNeighbour> Neighbours;
    FNeighbour PlayerBody;
    // People sitting on the benches near the hero (StreetLife.cpp Sit):
    // MetaHumans playing Epic's bench loop, re-seated as he moves.
    TArray<FNeighbour> Sitters;
    double SitWait=0;
    void Sit(double Dt);
    TSharedPtr<struct FDistrictDamage> DamageScene;
    float DriveWithDamage(double Delta,Dnipro::Input Keys);
    void ResetVehicleDamage();
    void PoseVehicles(double Delta);
    void PoseScooter(double Delta);
    void DriveGame(double Dt,Dnipro::Input Keys);
    bool LoadDamageScene();
    void TickDamageScene(double Dt);
    void ResetDamageScene();
    bool InspectDamage(double Radius,int32 MinDebris) const;
    bool SceneEffect(bool Large);
    bool DamageSurface(FVector Eye,FVector View,float Size,float Range,FVector* HitAt=nullptr,FVector* HitNormal=nullptr);
    // A bullet against the parked cars and the buses (VehicleDamage.cpp):
    // the nearest hit within Range (cm) dents the panel; false if none.
    bool ShootVehicles(FVector Eye,FVector Dir,double Range,FVector& HitAt,FVector& HitNormal);
    void BreakStreetProp(int32 Index,float Strength,FVector Travel);
    int32 DemoTick=-1;
    bool DemoTest=false;
    int32 DemoChecks=0;
    void DemoFrame();
    TArray<int32> LocalStreets;
    FVector2D LastCenter=FVector2D(-1000,-1000);
    double Repopulate=0;
    bool PreparePeople();
    void UpdateLife(double Dt,bool Jump);
    // Nineties regulars by the container sites, birds and drum smoke (Drunks.cpp).
    TArray<FNeighbour> Drunks;
    TArray<int32> DrunkSite,DrunkKind;
    TArray<FVector> DrunkSpot,Fires;
    TArray<UProceduralMeshComponent*> Bottles;
    double NinetiesTimer=0;
    bool PrepareDrunks(const TArray<FVector>& Human);
    void PoseDrunk(int32 Index,double Time);
    void UpdateNineties(double Dt);
    float Terrain(const FVector2D& At) const;
    bool OccupiedSet(double X,double Y,double Radius,bool Camera=false) const;
    void Studio(bool Open);
    void Collapse();
    void Daylight(bool Evening);
    bool Golden=false;
    void AnimateSet(double Dt);
    TArray<FFrontage> Frontages;
    UProceduralMeshComponent* Scenery=nullptr;
    FVector2D StudioStart;
    double StudioHeading=0,Shake=0;
    // Height of the ground under the player in metres, eased (sunken forecourt).
    double GroundM=0;
    // On foot: absolute height of the feet, vertical speed, airborne.
    double FootZ=0,FootVz=0,Stagger=0,StepDist=0;
    bool FootAir=false,JumpHeld=false;
    void Hop(double Dt,bool Jump);
    // The hero is one MetaHuman on foot, on the scooter and at the wheel.
    void PlaceHero(double Dt);
    // The scooter's model leans on its side stand by this much (degrees).
    static constexpr double ScooterStand=4.295;
    // Getting on and off the scooter: the body and the view ease from where
    // they were (Mount runs 1..0). TurnLean tips him into running turns.
    double Mount=0,ViewEase=0,TurnLean=0,LastYaw=0;
    FTransform MountFrom=FTransform::Identity;
    Dnipro::Camera ViewFrom{};
    // Fights on foot (Combat.cpp): fists and a Makarov PM, damage, ragdolls,
    // panic, people hitting back and dogs going for him.
    UProceduralMeshComponent* Pistol=nullptr;
    FVector MuzzleLocal=FVector(11.,0.,7.);
    double Swing=-1,HeroHit=-1,Calm=0,ShotWait=0;
    int32 HeroMove=0;
    bool Landed=false,Aiming=false,AttackHeld=false;
    bool AimAhead=false;   // staged shots: aim straight ahead, not at the shot camera's line
    void LoadWeapons();
    void Combat(APlayerController* PC,double Dt);
    void PlaceWeapon();
    void Strike();
    void Fire();
    void Damage(FNeighbour& N,double Amount,FVector Point,FVector Push,bool Head,bool Shot);
    void Kill(FNeighbour& N,FVector Point,FVector Push);
    void Ragdoll(FNeighbour& N,FVector Point,FVector Push);
    void Revive(FNeighbour& N);
    void Flinch(FNeighbour& N,FVector Point,FVector Push);
    void Alarm(FVector2D At,double Radius,int32 Kind);
    bool Behave(FNeighbour& N,double Dt,const FVector2D& Here);
    void HurtHero(double Amount,FVector2D From);
    bool CarHit(FNeighbour& N,double Speed,FVector2D Motion);
    UPROPERTY(Transient)
    TObjectPtr<UClass> HeroClass;
    Dnipro::DriveSim ReturnSim;
    FDniproVehicle SavedBike;
    int32 SavedSeat=0;
    Dnipro::RoadRules Walls;
    FDniproGPS GPS;
    Dnipro::Camera CameraPose{};
    TArray<FDniproVehicle> Vehicles;
    TArray<FDniproVehicle> Homes;
    TArray<FDniproTransit> Traffic;
    UProceduralMeshComponent* Rider=nullptr;
    int32 Active=0;
    bool Ready=false;
    int32 Survey=-1,SurveyFrames=0;
    void SurveyFrame();
    // -DniproShots=file: free camera poses for reference comparisons.
    TArray<FString> Shots;
    int32 ShotIndex=-1,ShotFrames=0,ShotTarget=-1;
    void ShotFrame();
    int32 TestTick=-1,FilmTick=-1;
    void ValidateControls(APlayerController* PC);
    // -DniproFightTest: punch, switch to the Makarov, shoot dead, ragdoll, panic.
    int32 FightTick=-1,FightVictim=-1,FightPasses=0;
    void ValidateFight(APlayerController* PC);
    void FilmFrame();
    float NoticeTime=0,NavTime=0;
    double Elapsed=0;
    void Notify(const FString& Line,float Duration=2.6f);
    bool LoadScene();
    bool LoadTown(const FJsonObject& Data);
    void MoveTo(const FString& Slug);
    void Sync(bool Immediate,double Delta);
    void Travel(int32 Index,bool Tour=false);
    void Target(const FVector2D& P,const FString& Name);
    void UpdateTask(double Dt);
    void Operate(APlayerController* PC);
    bool Busy(double X,double Y,double R,int32 Ignore) const;
    void ChangeSeat(bool CarsOnly);
    void Ride(int32 Index);
    void ResetRide();
    void Preferences(bool Save);
};
