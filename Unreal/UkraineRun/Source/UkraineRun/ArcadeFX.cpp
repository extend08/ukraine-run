#include "ArcadeFX.h"

#include "Camera/PlayerCameraManager.h"
#include "Components/AudioComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "GameFramework/Actor.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"

namespace DniproEffects
{
constexpr int32 Cloud = 0, Glow = 1, Stone = 2;
constexpr int32 MaxClouds = 288, MaxHot = 240, MaxChips = 232, MaxGlass = 192;
constexpr int32 MaxLeafLitter = 34, MaxMotes = 76;
constexpr int32 FlashCount = 3, Rate = 24000;
constexpr int32 Cell = 128, Side = 4 * Cell;

static float Unit(float X) { return FMath::Clamp(X, 0.f, 1.f); }
static float Smooth(float X) { X = Unit(X); return X*X*(3.f-2.f*X); }

// Eight different ridged cloud masks, four incandescent plumes, one soft
// flash, a narrow spark, pollen and a filament tuft.
static UTexture2D* Atlas()
{
    TArray<uint8> Pixels;
    Pixels.SetNumZeroed(Side * Side * 4);
    for (int32 Tile = 0; Tile < 16; ++Tile)
    {
        const float Seed = 2.16f + Tile*9.37f;
        for (int32 J = 0; J < Cell; ++J)
        for (int32 I = 0; I < Cell; ++I)
        {
            const float X = (2.f*I+1.f)/Cell-1.f, Y = (2.f*J+1.f)/Cell-1.f;
            const float R = FMath::Sqrt(X*X + Y*Y);
            if (R >= .985f) continue;
            float A = 0, Shade = 1;
            if (Tile == 12) A = FMath::Pow(1.f-R, 2.7f);
            else if (Tile == 13) A = FMath::Exp(-14.f*X*X) * Smooth(1.f-R);
            else if (Tile == 14) A = FMath::Exp(-7.1f*R*R)*Smooth(4.f-4.f*R);
            else if (Tile == 15)
            {
                const float Angle=FMath::Atan2(Y,X);
                const float Fiber=FMath::Square(FMath::Cos(11.f*Angle+1.3f*R));
                const float Tuft=Smooth((.94f-R)*3.4f)*Smooth(1.2f-2.f*Y);
                A=Unit(.86f*FMath::Exp(-32.f*R*R)+Tuft*(.14f+.62f*Fiber));
            }
            else
            {
                const FVector2D UV(X*1.83f + Seed, Y*1.83f - Seed);
                float Noise = 0, Weight = .68f;
                FVector2D P = UV;
                for (int32 Octave = 0; Octave < 5; ++Octave)
                {
                    Noise += Weight * FMath::PerlinNoise2D(P);
                    P = FVector2D(P.X*1.74 - P.Y*1.08, P.X*1.08 + P.Y*1.74);
                    Weight *= .53f;
                }
                const float Shape = 1.f - R + Noise * .44f;
                const float Rim = Smooth((.985f-R)*5.f);
                if (Tile < 8)
                {
                    A = Rim * Smooth((Shape-.16f)*1.6f);
                    Shade = Unit(.72f + Noise*.49f - Y*.17f);
                }
                else
                {
                    A = Rim * Smooth((Shape-.24f)*2.1f);
                    Shade = Unit(Shape*.84f + Noise*.52f + .09f);
                }
            }
            const int32 Offset = 4*((Tile/4*Cell + J)*Side + Tile%4*Cell + I);
            const bool Fire = Tile >= 8 && Tile < 12;
            const FColor C = FLinearColor(Shade, Fire ? Shade*Shade : Shade,
                Fire ? Shade*Shade*Shade : Shade, A).ToFColor(true);
            Pixels[Offset] = C.B;
            Pixels[Offset+1] = C.G;
            Pixels[Offset+2] = C.R;
            Pixels[Offset+3] = C.A;
        }
    }
    UTexture2D* Result = UTexture2D::CreateTransient(Side, Side, PF_B8G8R8A8, NAME_None,
        TConstArrayView64<uint8>(Pixels.GetData(), Pixels.Num()));
    if (Result)
    {
        Result->SRGB = true;
        Result->Filter = TF_Bilinear;
        Result->UpdateResource();
    }
    return Result;
}

// A finite, non-tonal impact with a short air crack and a low, diffuse tail.
static void ImpactSamples(TArray<int16>& PCM)
{
    FRandomStream Noise(3982);
    PCM.SetNumUninitialized(Rate * 2);
    float Bass = 0, Low = 0, Body = 0, Tick = 0;
    for (int32 I = 0; I < PCM.Num(); ++I)
    {
        const float T = static_cast<float>(I)/Rate;
        const float White = Noise.FRand()*2.f-1.f;
        Low += .049f*(White-Low);
        Bass += .022f*(Low-Bass);
        Body += .21f*(White-Body);
        if (Noise.FRand() < .00093f) Tick = .43f;
        Tick *= .947f;
        const float Sample = (White-Body)*(.5f * FMath::Exp(-57.f*T) + Tick) +
            Body*.91f*FMath::Exp(-8.1f*T) + Bass*6.3f*FMath::Exp(-2.92f*T);
        const float Gain = Smooth(T*490.f) * Smooth((2.f-T)*4.f);
        PCM[I] = static_cast<int16>(24000.f * Gain * Sample / (1.f+FMath::Abs(Sample)));
    }
}

struct FSprite
{
    FVector P = FVector::ZeroVector, V = FVector::ZeroVector;
    FLinearColor Tint = FLinearColor::White;
    float Age = 0, Life = 1, Size = 1, Drag = 1, Rise = 0;
    float Rotation = 0, Spin = 0, Depth = 0;
    int32 Tile = 0;
    bool Dust = false;
};

struct FChip
{
    FVector P, V, Axis, Extent;
    FLinearColor Tint;
    float Ground, Life, Angle, Angular;
    float Age = 0;
    int32 Hops = 0;
    bool Brick = false;
};

struct FLitter
{
    FVector P, V, Side;
    FLinearColor Color;
    float Z, Length, Phase, Spin, Life, Age=0.f;
    bool Settled=false;
};

struct FMote
{
    FVector P=FVector::ZeroVector;
    float Age, Life, Radius, Phase;
    bool Fluff;
};

static FVector Breeze(const FVector& P,float Clock)
{
    // Shared, spatially continuous eddies. Nearby particles travel together.
    const float Beat=.74f*Clock+float(.0021*P.X-.0012*P.Y);
    const float Roll=1.21f*Clock+float(.0034*P.Y+.0042*P.Z);
    return FVector(28.+17.*FMath::Sin(Beat),-11.+20.*FMath::Cos(Roll*.62f),
                   6.*FMath::Sin(Roll)+4.*FMath::Cos(Beat*1.3f));
}

struct FShard
{
    FVector P, V, Axis;
    FQuat Initial;
    float Age, Life, Spin, Length, Width, Skew;
    int32 Hops = 0;
};

// A high-water vertex buffer for each layer. New particles only fill free
// slots. Rebuild topology only if the previous capacity was exceeded.
struct FBatch
{
    TArray<FVector> Positions, Normals;
    TArray<FVector2D> UV;
    TArray<FColor> Colors;
    TArray<int32> Indices;
    TArray<FProcMeshTangent> Tangents;
    int32 Capacity = 0;

    void Clear()
    {
        Positions.Reset();
        Colors.Reset();
        Normals.Reset();
        UV.Reset();
    }

    void Vertex(const FVector& P, const FVector& N, const FVector2D& Tex, const FColor& C)
    {
        Positions.Add(P);
        Normals.Add(N);
        UV.Add(Tex);
        Colors.Add(C);
    }

    void Submit(UProceduralMeshComponent* Layer, bool Quads)
    {
        if (!Layer) return;
        if (Positions.IsEmpty())
        {
            if (Layer->IsVisible()) Layer->SetVisibility(false);
            return;
        }
        const bool Grow = Capacity < Positions.Num();
        if (Grow)
        {
            const int32 Group = Quads ? 64 : 192;
            Capacity = ((Positions.Num()+Group-1)/Group)*Group;
            Indices.Reset();
            for (int32 I = 0; I < Capacity; I += Quads ? 4 : 3)
            {
                Indices.Add(I); Indices.Add(I+1); Indices.Add(I+2);
                if (Quads) { Indices.Add(I); Indices.Add(I+2); Indices.Add(I+3); }
            }
        }
        // Collapse unused primitives at a live position so bounds stay local.
        const FVector Pad = Positions[0];
        while (Positions.Num() < Capacity)
            Vertex(Pad, FVector::UpVector, FVector2D::ZeroVector, FColor::Transparent);
        if (Grow) Layer->CreateMeshSection(0, Positions, Indices, Normals, UV, Colors, Tangents, false);
        else Layer->UpdateMeshSection(0, Positions, Normals, UV, Colors, Tangents);
        if (!Layer->IsVisible()) Layer->SetVisibility(true);
    }
};

// Rubber left on the road: a ring of short quads, one strip for each wheel.
struct FStreaks
{
    static constexpr int32 Max=900;
    TArray<FVector> Positions,Normals;
    TArray<FVector2D> UV;
    TArray<FColor> Colors;
    TArray<FProcMeshTangent> Tangents;
    FVector Left[4],Right[4],At[4];
    float Alpha[4]={},Run[4]={};
    double Seen[4]={-9.,-9.,-9.,-9.};
    int32 Next=0;
    bool Dirty=false,Built=false;
};

struct FFlash
{
    float Time = 0;
    float Power = 1;
};
}

struct FDniproFXPool
{
    FRandomStream Random{17982};
    FRandomStream WindStream{91033};
    TWeakObjectPtr<ADirectionalLight> Sun;
    TArray<DniproEffects::FMote> Motes;
    TArray<DniproEffects::FLitter> Leaves;
    TArray<DniproEffects::FSprite> Mist, Hot;
    TArray<DniproEffects::FChip> Chips;
    TArray<DniproEffects::FShard> Glass;
    TArray<TWeakObjectPtr<UAudioComponent>> Impacts;
    TArray<int16> Samples;
    DniproEffects::FBatch Buffers[3];
    DniproEffects::FFlash Flash[DniproEffects::FlashCount];
    DniproEffects::FStreaks Rubber;
    float TyreBudget = 0;
    int32 NextLight = 0;
    float DustBudget = 0, StoneBudget = 0, AudioDelay = 0, IdleDelay = 0, PlumeDelay = 0;
    float Clock = 0, LeafBudget = 0, GritBudget = 0, SmokeBudget = 0;

    FDniproFXPool()
    {
        Mist.Reserve(DniproEffects::MaxClouds);
        Hot.Reserve(DniproEffects::MaxHot);
        Chips.Reserve(DniproEffects::MaxChips);
        Glass.Reserve(DniproEffects::MaxGlass);
        Leaves.Reserve(DniproEffects::MaxLeafLitter);
        Motes.Reserve(DniproEffects::MaxMotes);
        DniproEffects::ImpactSamples(Samples);
    }

    float Rand(float Lo, float Hi) { return Lo + Random.FRand()*(Hi-Lo); }

    void Sprite(int32 Tile, FVector P, FVector V, FLinearColor Tint, float Size,
                float Life, float Drag, float Rise, float Delay = 0, bool Dust = false)
    {
        using namespace DniproEffects;
        TArray<FSprite>& Set = Tile < 8 ? Mist : Hot;
        if (Set.Num() >= (Tile < 8 ? MaxClouds : MaxHot)) return;
        FSprite& S = Set.AddDefaulted_GetRef();
        S.Tile = Tile;
        S.P = P;
        S.V = V;
        S.Tint = Tint;
        S.Age = -Delay;
        S.Life = Life;
        S.Size = Size;
        S.Drag = Drag;
        S.Rise = Rise;
        S.Rotation = Rand(-3.14f, 3.14f);
        S.Spin = Rand(-.62f, .62f);
        S.Dust = Dust;
    }

    void Chip(FVector P, FVector V, float Floor, float Size, float Life, bool Gravel, bool Brick = false)
    {
        using namespace DniproEffects;
        if (Chips.Num() >= MaxChips) return;
        FChip& C = Chips.AddDefaulted_GetRef();
        C.P = P;
        C.V = V;
        C.Ground = Floor;
        C.Life = Life;
        C.Extent = FVector(Size, Size*Rand(.49f, .94f), Size*Rand(.29f, .64f));
        C.Axis = Random.VRand();
        C.Angle = Rand(0.f,6.28f);
        C.Angular = Rand(-22.f, 22.f);
        const float Tone = Gravel ? Rand(.034f,.14f) : Rand(.037f,.27f);
        C.Tint = FLinearColor(Tone, Tone*.89f, Tone*.72f);
        C.Brick = Brick;
        if (Brick)
        {
            const float Clay = Rand(.17f,.39f);
            C.Tint = FLinearColor(Clay, Clay*Rand(.29f,.55f), Clay*.19f);
            C.Extent = FVector(Size,Size*Rand(.46f,.75f),Size*.36f);
        }
    }
};

namespace DniproNiagara
{
// Size of the pack's systems against the game's world; -DniproFxScale=a,b,c overrides.
static float ImpactScale=2.2f,FireScale=2.f,PlumeScale=1.6f;
// Epic's Niagara Examples Pack (Fab, free; Epic content for Unreal projects).
enum : int32 { Muzzle, Tracer, Concrete, Metal, Glass, Wood, Sparks, Plume, Fire, Footstep, Count };
const TCHAR* const Paths[Count]={
    TEXT("/Game/NiagaraExamples/FX_Weapons/MuzzleFlashes/NS_MuzzleFlash.NS_MuzzleFlash"),
    TEXT("/Game/NiagaraExamples/FX_Weapons/Trails/NS_BulletTracer.NS_BulletTracer"),
    TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Concrete.NS_Impact_Concrete"),
    TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Metal.NS_Impact_Metal"),
    TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Glass.NS_Impact_Glass"),
    TEXT("/Game/NiagaraExamples/FX_Weapons/Impacts/NS_Impact_Wood.NS_Impact_Wood"),
    TEXT("/Game/NiagaraExamples/FX_Sparks/NS_Spark_Burst.NS_Spark_Burst"),
    TEXT("/Game/NiagaraExamples/FX_Smoke/NS_Smoke_Plume.NS_Smoke_Plume"),
    TEXT("/Game/NiagaraExamples/FX_Misc/NS_Fire.NS_Fire"),
    TEXT("/Game/NiagaraExamples/FX_Footstep/NS_Footstep_Gravel.NS_Footstep_Gravel"),
};
}

UArcadeFX::UArcadeFX()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void UArcadeFX::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer) return;
    Pool = MakeShared<FDniproFXPool>();
    for (TActorIterator<ADirectionalLight> It(GetWorld()); It; ++It)
    {
        Pool->Sun=*It;
        break;
    }
    UTexture2D* Pattern = DniproEffects::Atlas();
    const TCHAR* Paths[] = {
        TEXT("/Game/Dnipro/M_ArcMist.M_ArcMist"),
        TEXT("/Game/Dnipro/M_ArcGlow.M_ArcGlow"),
        TEXT("/Game/Dnipro/M_Base.M_Base")
    };
    for (int32 I = 0; I < 3; ++I)
    {
        UMaterialInterface* Parent = LoadObject<UMaterialInterface>(nullptr, Paths[I]);
        if (!Parent || (I < 2 && !Pattern))
        {
            UE_LOG(LogTemp, Warning, TEXT("Dnipro FX surface unavailable: %s"), Paths[I]);
            Layers.Add(nullptr);
            continue;
        }
        UProceduralMeshComponent* Layer = NewObject<UProceduralMeshComponent>(GetOwner(), NAME_None, RF_Transient);
        Layer->SetupAttachment(GetOwner()->GetRootComponent());
        Layer->SetAbsolute(true, true, true);
        Layer->SetMobility(EComponentMobility::Movable);
        Layer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Layer->SetGenerateOverlapEvents(false);
        Layer->SetCanEverAffectNavigation(false);
        Layer->SetCastShadow(false);
        Layer->SetVisibility(false);
        if (I < 2)
        {
            UMaterialInstanceDynamic* Mat = UMaterialInstanceDynamic::Create(Parent, Layer);
            Mat->SetTextureParameterValue(TEXT("Atlas"), Pattern);
            Layer->SetMaterial(0, Mat);
            Layer->SetTranslucentSortPriority(I+1);
        }
        else Layer->SetMaterial(0, Parent);
        Layer->RegisterComponent();
        Layers.Add(Layer);
    }
    for (int32 I = 0; I < DniproEffects::FlashCount; ++I)
    {
        UPointLightComponent* Light = NewObject<UPointLightComponent>(GetOwner(), NAME_None, RF_Transient);
        Light->SetupAttachment(GetOwner()->GetRootComponent());
        Light->SetAbsolute(true, true, true);
        Light->SetMobility(EComponentMobility::Movable);
        Light->SetCastShadows(false);
        Light->SetUseInverseSquaredFalloff(false);
        Light->SetLightFalloffExponent(2.8f);
        Light->SetSourceRadius(67.f);
        Light->SetVisibility(false);
        Light->RegisterComponent();
        Lights.Add(Light);
    }
    if (auto* Tread=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Tread.M_Tread"),nullptr,LOAD_Quiet|LOAD_NoWarn))
    {
        Streaks=NewObject<UProceduralMeshComponent>(GetOwner(),NAME_None,RF_Transient);
        Streaks->SetupAttachment(GetOwner()->GetRootComponent());
        Streaks->SetAbsolute(true,true,true);
        Streaks->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Streaks->SetGenerateOverlapEvents(false);
        Streaks->SetCanEverAffectNavigation(false);
        Streaks->SetCastShadow(false);
        Streaks->SetMaterial(0,Tread);
        Streaks->RegisterComponent();
    }
    Falloff = NewObject<USoundAttenuation>(this);
    Falloff->Attenuation.bAttenuate = true;
    Falloff->Attenuation.bSpatialize = true;
    Falloff->Attenuation.AttenuationShapeExtents = FVector(840, 0, 0);
    Falloff->Attenuation.FalloffDistance = 9700.f;
    int32 Found=0;
    FString Sizes;
    if (FParse::Value(FCommandLine::Get(),TEXT("DniproFxScale="),Sizes))
    {
        TArray<FString> Parts;
        Sizes.ParseIntoArray(Parts,TEXT(","));
        if (Parts.Num()==3)
        {
            DniproNiagara::ImpactScale=FCString::Atof(*Parts[0]);
            DniproNiagara::FireScale=FCString::Atof(*Parts[1]);
            DniproNiagara::PlumeScale=FCString::Atof(*Parts[2]);
        }
    }
    for (const TCHAR* Path:DniproNiagara::Paths)
    {
        UNiagaraSystem* System=LoadObject<UNiagaraSystem>(nullptr,Path,nullptr,LOAD_Quiet|LOAD_NoWarn);
        Systems.Add(System);
        Found+=System!=nullptr;
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_NIAGARA systems=%d/%d"),Found,int32(DniproNiagara::Count));
}

void UArcadeFX::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    for (auto& Light : Lights) if (IsValid(Light.Get())) Light->DestroyComponent();
    for (auto& Mesh : Layers) if (IsValid(Mesh.Get())) Mesh->DestroyComponent();
    if (IsValid(Streaks.Get())) Streaks->DestroyComponent();
    Streaks = nullptr;
    Layers.Reset();
    Lights.Reset();
    Falloff = nullptr;
    for (auto& Pair:Kept) if (Pair.Value.Source.IsValid()) Pair.Value.Source->DestroyComponent();
    Kept.Reset();
    Pool.Reset();
    Super::EndPlay(EndPlayReason);
}

void UArcadeFX::TyreSmoke(FVector Contact,FVector Velocity,float Slip,float Loose,float DeltaSeconds,int32 Wheel)
{
    if (!Pool || DeltaSeconds<=0.f || Wheel<0 || Wheel>3) return;
    auto& FX=*Pool;
    Velocity.Z=0.;
    const float Speed=float(Velocity.Size());
    if (Speed<120.f) return;
    Slip=DniproEffects::Unit(Slip);
    Loose=DniproEffects::Unit(Loose);
    const float Hard=1.f-DniproEffects::Smooth((Loose-.15f)*2.6f);
    const FVector Way=Velocity/Speed,Side(-Way.Y,Way.X,0.);
    const float Travel=Speed*FMath::Min(DeltaSeconds,.08f);
    FX.TyreBudget+=Travel*Slip*(.026f+.006f*Loose);
    while (FX.TyreBudget>=1.f)
    {
        FX.TyreBudget-=1.f;
        const FVector Where=Contact-Way*FX.Rand(0.f,Travel)+Side*FX.Rand(-9.f,9.f)+FVector(0.,0.,FX.Rand(9.f,20.f));
        const FVector Wind=Velocity*FX.Rand(.06f,.2f)+Side*FX.Rand(-70.f,70.f)+DniproEffects::Breeze(Where,FX.Clock)
            +FVector(0.,0.,FX.Rand(24.f,75.f));
        const float Grey=FX.Rand(.62f,.8f),Earth=FX.Rand(.38f,.55f);
        const FLinearColor Tint=FMath::Lerp(FLinearColor(Earth,Earth*.74f,Earth*.47f),FLinearColor(Grey,Grey,Grey*1.02f),Hard);
        FX.Sprite(FX.Random.RandRange(0,7),Where,Wind,
            FLinearColor(Tint.R,Tint.G,Tint.B,FMath::Lerp(.30f,.34f,Hard)*(.45f+.55f*Slip)),
            FX.Rand(38.f,74.f),FX.Rand(1.1f,2.3f),1.5f,16.f,0,true);
        if (Loose>.4f)
            FX.Chip(Where,-Way*FX.Rand(40.f,240.f)+Side*FX.Rand(-190.f,190.f)+FVector(0.,0.,FX.Rand(90.f,260.f)),
                float(Contact.Z),FX.Rand(.7f,2.2f),FX.Rand(.5f,1.1f),true);
    }
    // The streak on the road.
    auto& Mark=FX.Rubber;
    const double Now=GetWorld()->GetTimeSeconds();
    if (Hard<.35f || !Streaks) { Mark.Seen[Wheel]=-9.; return; }
    const FVector Centre=Contact+FVector(0.,0.,1.1);
    const FVector L=Centre-Side*7.5,R=Centre+Side*7.5;
    const float Alpha=.72f*Hard*DniproEffects::Smooth((Slip-.3f)*2.f);
    const double Step=FVector::Dist2D(Centre,Mark.At[Wheel]);
    if (Now-Mark.Seen[Wheel]>.25 || Step>260.)
    {
        Mark.Left[Wheel]=L; Mark.Right[Wheel]=R; Mark.At[Wheel]=Centre;
        Mark.Alpha[Wheel]=0.f;
        Mark.Seen[Wheel]=Now;
        return;
    }
    Mark.Seen[Wheel]=Now;
    if (Step<22.) return;
    if (Mark.Positions.IsEmpty())
    {
        const int32 N=DniproEffects::FStreaks::Max*4;
        Mark.Positions.Init(Centre,N);
        Mark.Normals.Init(FVector::UpVector,N);
        Mark.UV.Init(FVector2D::ZeroVector,N);
        Mark.Colors.Init(FColor(0,0,0,0),N);
        Mark.Tangents.Init(FProcMeshTangent(1.f,0.f,0.f),N);
    }
    const int32 I=4*Mark.Next;
    Mark.Next=(Mark.Next+1)%DniproEffects::FStreaks::Max;
    const FVector Quad[]={Mark.Left[Wheel],Mark.Right[Wheel],R,L};
    const float Edge[]={Mark.Alpha[Wheel],Mark.Alpha[Wheel],Alpha,Alpha};
    const float V0=Mark.Run[Wheel],V1=V0+float(Step*.01);
    const FVector2D Tex[]={{0.,V0},{1.,V0},{1.,V1},{0.,V1}};
    for (int32 K=0;K<4;++K)
    {
        Mark.Positions[I+K]=Quad[K];
        Mark.UV[I+K]=Tex[K];
        Mark.Colors[I+K]=FColor(255,255,255,uint8(255.f*Edge[K]));
    }
    Mark.Left[Wheel]=L; Mark.Right[Wheel]=R; Mark.At[Wheel]=Centre;
    Mark.Alpha[Wheel]=Alpha;
    Mark.Run[Wheel]=V1>400.f?0.f:V1;
    Mark.Dirty=true;
}

void UArcadeFX::Footfall(FVector Foot,FVector Velocity,float Loose,float Strength)
{
    if (!Pool) return;
    auto& FX=*Pool;
    Loose=DniproEffects::Unit(Loose);
    Strength=FMath::Clamp(Strength,0.f,1.f);
    // Feet raise dust from earth and sand; asphalt and paving stay clean.
    if (Loose<.2f) return;
    if (Loose>.45f && Strength>.4f) Spawn(DniproNiagara::Footstep,Foot,Velocity.Rotation(),.28f+.26f*Strength);
    const int32 Count=FMath::RoundToInt(2.2f*Loose*(.4f+1.3f*Strength));
    Velocity.Z=0;
    for (int32 I=0;I<Count;++I)
    {
        const FVector Where=Foot+FVector(FX.Rand(-9.f,9.f),FX.Rand(-9.f,9.f),FX.Rand(2.f,7.f));
        const FVector Drift=-Velocity*FX.Rand(.04f,.12f)+FVector(FX.Rand(-26.f,26.f),FX.Rand(-26.f,26.f),FX.Rand(8.f,30.f))*(.6f+Strength)
            +DniproEffects::Breeze(Where,FX.Clock);
        const float Color=FX.Rand(.42f,.58f);
        FX.Sprite(FX.Random.RandRange(0,7),Where,Drift,
            FLinearColor(Color,Color*.76f,Color*.5f,(.03f+.15f*Loose)*(.5f+.5f*Strength)),
            FX.Rand(11.f,23.f)*(.7f+.6f*Strength),FX.Rand(.45f,.9f)+.5f*Loose,.9f,2.2f,0,true);
    }
}

void UArcadeFX::TireTrail(FVector WorldOrigin, FVector VelocityCms, float LooseSurface01,
                         bool bScooter, float DeltaSeconds, FVector ForwardHint)
{
    if (!Pool || DeltaSeconds <= 0) return;
    auto& FX = *Pool;
    VelocityCms.Z = 0;
    const float Speed = static_cast<float>(VelocityCms.Size());
    if (bScooter && Speed < 710.f)
    {
        FX.IdleDelay -= DeltaSeconds;
        if (FX.IdleDelay <= 0.f)
        {
            FX.IdleDelay = FX.Rand(.071f,.136f);
            FVector Facing = ForwardHint.GetSafeNormal2D();
            if (Facing.IsNearlyZero()) Facing = VelocityCms.GetSafeNormal2D();
            if (Facing.IsNearlyZero()) Facing = GetOwner()->GetActorForwardVector().GetSafeNormal2D();
            // The model's tailpipe sits 12.7 cm right and 24.8 cm behind
            // the rear tyre. Let the wind carry the puff after it leaves.
            const FVector Tip = WorldOrigin - Facing*24.8 + FVector(-Facing.Y,Facing.X,0.)*12.7
                + FVector(0.,0.,27.);
            const FVector Drift = -Facing*FX.Rand(76.f,130.f) + FVector(9.,-6.,FX.Rand(6.f,18.f));
            FX.Sprite(FX.Random.RandRange(0,7), Tip, Drift,
                FLinearColor(.51f,.55f,.58f,.18f*(1.f-Speed/710.f)),
                FX.Rand(21.f,36.f), FX.Rand(.59f,.91f), 2.67f, 44.f, 0, true);
        }
    }
    if (Speed < 95.f) return;
    const FVector Forward = VelocityCms/Speed;
    const FVector Sideways(-Forward.Y, Forward.X, 0);
    const float Loose = DniproEffects::Unit(LooseSurface01);
    const float Wake = DniproEffects::Smooth((Speed-95.f)/1030.f);
    const float Travel = Speed * FMath::Min(DeltaSeconds, .08f);
    // Distance budgets preserve density at different frame rates. On hard
    // surfaces most of the trace is a low, barely visible veil.
    const float Contacts = bScooter ? 1.f : 1.8f;
    FX.DustBudget += Travel * Contacts * (.0047f + .017f*Loose) * (.45f+.55f*Wake);
    FX.StoneBudget += Travel * Contacts * (.00023f+.015f*Loose*Loose) * Wake;
    FX.GritBudget += Travel * Contacts * (.00075f+.017f*Loose) * Wake;
    // Broken pockets of leaf litter collect along the shoulder. The two
    // vortices behind the rear wheels pull a few into the slipstream.
    const float Patchiness=DniproEffects::Smooth(.40f+.78f*FMath::Sin(
        float(WorldOrigin.X*.0042+WorldOrigin.Y*.0027)));
    FX.LeafBudget += Travel*Wake*Contacts*Patchiness*(.0016f+.0078f*Loose);
    auto Patch = [&]()
    {
        const float Axle = bScooter ? 0.f : (FX.Random.FRand() < .5f ? -72.f : 72.f);
        return WorldOrigin - Forward*FX.Rand(0.f, Travel) + Sideways*(Axle+FX.Rand(-7.f,7.f));
    };
    while (FX.DustBudget >= 1.f)
    {
        FX.DustBudget -= 1.f;
        const FVector Where = Patch() + FVector(0, 0, FX.Rand(14.f,27.f));
        const FVector Wind = Sideways*FX.Rand(-104.f,104.f) - Forward*FX.Rand(9.f,41.f)
            + DniproEffects::Breeze(Where,FX.Clock)+FVector(0,0,FX.Rand(19.f,55.f)*(1.f+Wake*Loose));
        const float Color = FX.Rand(.30f,.44f);
        const float Alpha = (.03f+.25f*Loose) * (.24f+.76f*Wake) * FX.Rand(.6f,1.f);
        const float Radius = FX.Rand(55.f,106.f)*(bScooter?.99f:1.15f) * (.8f+.54f*Loose);
        FX.Sprite(FX.Random.RandRange(0,7), Where, Wind,
            FLinearColor(Color,Color*.72f,Color*.43f,Alpha), Radius, FX.Rand(.56f,1.13f)+.92f*Loose,
            .94f, 5.4f, 0, true);
    }
    while (FX.StoneBudget >= 1.f)
    {
        FX.StoneBudget -= 1.f;
        const FVector Where = Patch() + FVector(0, 0, 3);
        const FVector V = -Forward*FX.Rand(94.f,389.f) + Sideways*FX.Rand(-188.f,188.f)
            + FVector(0,0,FX.Rand(86.f,248.f)*(.66f+.34f*Wake));
        FX.Chip(Where, V, static_cast<float>(WorldOrigin.Z), FX.Rand(1.15f,2.85f), FX.Rand(.58f,1.24f), true);
    }
    while (FX.GritBudget >= 1.f)
    {
        FX.GritBudget -= 1.f;
        if (FX.Chips.Num()>DniproEffects::MaxChips-36) continue;
        const FVector Where=Patch()+FVector(0.,0.,2.);
        const FVector V=-Forward*FX.Rand(41.f,218.f)+Sideways*FX.Rand(-167.f,167.f)
            +FVector(0.,0.,FX.Rand(64.f,165.f));
        FX.Chip(Where,V,float(WorldOrigin.Z),FX.Rand(.38f,1.11f),FX.Rand(.38f,.84f),true);
    }
    while (FX.LeafBudget>=1.f)
    {
        FX.LeafBudget-=1.f;
        if (FX.Leaves.Num()>=DniproEffects::MaxLeafLitter) continue;
        auto& L=FX.Leaves.AddDefaulted_GetRef();
        L.Side=Sideways*(FX.Random.FRand()<.5f?-1.:1.);
        L.Z=float(WorldOrigin.Z)-2.3f;
        L.P=WorldOrigin-Forward*FX.Rand(0.f,Travel)+L.Side*FX.Rand(
            bScooter?15.f:64.f,bScooter?54.f:116.f);
        L.V=L.Side*FX.Rand(42.f,177.f)+Forward*(FMath::Min(330.f,Speed*.25f)*FX.Rand(.4f,1.f))
            +FVector(0.,0.,FX.Rand(98.f,261.f)*(.42f+.58f*Wake));
        L.Length=FX.Rand(3.4f,7.4f);
        L.Phase=FX.Rand(-UE_PI,UE_PI);
        L.Spin=FX.Rand(8.f,19.f)*(L.Phase<0.f?-1.f:1.f);
        L.Life=FX.Rand(2.3f,3.9f);
        const float Dry=FX.Random.FRand();
        L.Color=FLinearColor(.08f+.26f*Dry,.15f+.024f*Dry,.022f+.018f*Dry);
    }
}

void UArcadeFX::BreakGlass(FVector Origin, float WidthCm, FVector Outward)
{
    if (!Pool || WidthCm <= 0.f) return;
    auto& FX = *Pool;
    Outward = Outward.GetSafeNormal2D();
    if (Outward.IsNearlyZero())
    {
        // The two storefront rows face the centre of the film set street.
        constexpr double CentreX = (1696. - 1120.) * 100.;
        Outward = FVector(Origin.X < CentreX ? 1. : -1., 0., 0.);
    }
    const FVector Lateral(-Outward.Y, Outward.X, 0.);
    const float Span = FMath::Min(WidthCm, 420.f);
    Impact(Origin,Outward,-Outward,2,FMath::Clamp(Span/120.f,.6f,2.5f));
    const int32 Count = FMath::Clamp(FMath::RoundToInt(Span*.074f), 6, 24);
    for (int32 I = 0; I < Count && FX.Glass.Num() < DniproEffects::MaxGlass; ++I)
    {
        auto& S = FX.Glass.AddDefaulted_GetRef();
        const float Fraction = (I + FX.Random.FRand()) / Count - .5f;
        const float Height = FMath::Min(59.f, Span*.33f);
        S.P = Origin + Outward*FX.Rand(6.f,16.f) + Lateral*(Fraction*Span)
            + FVector(0.,0.,FX.Rand(-Height,Height));
        S.P.Z = FMath::Max(14., S.P.Z);
        S.V = Outward*FX.Rand(114.f,401.f) + Lateral*(Fraction*249.f+FX.Rand(-94.f,94.f))
            + FVector(0.,0.,FX.Rand(-128.f,173.f));
        S.Initial = FQuat(Outward, FX.Rand(-UE_PI,UE_PI)) *
            FQuat::FindBetweenNormals(FVector::UpVector,Outward);
        S.Axis = FX.Random.VRand();
        S.Age = -FX.Rand(0.f,.087f);
        S.Spin = FX.Rand(8.f,26.f);
        S.Length = FX.Rand(3.2f,12.3f);
        S.Width = S.Length*FX.Rand(.22f,.74f);
        S.Skew = FX.Rand(-.81f,.66f);
        S.Life = FMath::Sqrt(float(S.P.Z)/490.f) + FX.Rand(1.14f,2.35f);
    }
}

void UArcadeFX::Flicker(FVector Where,FVector Out,float Size)
{
    if (!Pool) return;
    auto& FX=*Pool;
    Spawn(DniproNiagara::Sparks,Where+Out*3.,Out.Rotation(),FMath::Clamp(Size*.45f,.2f,1.f));
    FX.Sprite(12,Where+Out*5.,Out*42.,FLinearColor(1.f,.56f,.18f,.94f),
        Size*68.f,.079f,1.f,0.f);
    for (int I=0;I<9;++I)
    {
        FVector Drift=Out*FX.Rand(115.f,330.f)+FX.Random.VRand()*126.;
        Drift.Z+=83.;
        FX.Sprite(12,Where+Out*4.,Drift,FLinearColor(1.f,.48f,.14f,.98f),
            Size*FX.Rand(3.f,10.f),FX.Rand(.09f,.31f),1.55f,-590.f);
    }
}

void UArcadeFX::Muzzle(FVector Where,FVector Out)
{
    if (!Pool) return;
    auto& FX=*Pool;
    // Epic's flash with its smoke and the brass ejected to the right, over
    // the game's own bright flash below.
    if (UNiagaraComponent* Flash=Spawn(DniproNiagara::Muzzle,Where,Out.Rotation(),.8f))
        Flash->SetVariableFloat(TEXT("Global Scale"),.8f);
    FX.Sprite(12,Where+Out*3.,Out*30.,FLinearColor(1.f,.72f,.32f,1.f),FX.Rand(13.f,18.f),.045f,1.f,0.f);
    FX.Sprite(13,Where+Out*7.,Out*60.,FLinearColor(1.f,.55f,.2f,.9f),FX.Rand(8.f,11.f),.035f,1.f,0.f);
    for (int I=0;I<3;++I)
        FX.Sprite(FX.Random.RandRange(0,7),Where+Out*6.,Out*FX.Rand(60.f,140.f)+FX.Random.VRand()*20.,
            FLinearColor(.62f,.6f,.57f,.22f),FX.Rand(6.f,10.f),FX.Rand(.4f,.8f),1.6f,26.f);
}

void UArcadeFX::Blood(FVector Where,FVector Out,float Amount)
{
    if (!Pool) return;
    auto& FX=*Pool;
    const int32 Drops=4+int32(10.f*FMath::Clamp(Amount,0.f,1.f));
    for (int I=0;I<Drops;++I)
    {
        FVector Spray=Out*FX.Rand(90.f,260.f)+FX.Random.VRand()*FX.Rand(30.f,90.f);
        Spray.Z+=FX.Rand(20.f,70.f);
        FX.Sprite(FX.Random.RandRange(0,7),Where,Spray,FLinearColor(.28f,.015f,.012f,.92f),
            FX.Rand(2.5f,6.f)*(.7f+Amount),FX.Rand(.25f,.55f),1.2f,-520.f);
    }
}

void UArcadeFX::Steam(FVector Vent,FVector Slipstream,float Wear)
{
    if (!Pool || Pool->Mist.Num()>=DniproEffects::MaxClouds-24) return;
    auto& FX=*Pool;
    const FVector Drift=Slipstream+FVector(FX.Rand(-12.f,36.f),FX.Rand(-21.f,6.f),FX.Rand(47.f,107.f));
    const float Grey=.67f-.46f*Wear;
    FX.Sprite(FX.Random.RandRange(0,7),Vent,Drift,FLinearColor(Grey,Grey,Grey*1.06f,.16f+.25f*Wear),
        FX.Rand(46.f,85.f)*(.7f+.6f*Wear),FX.Rand(.67f,1.54f),1.35f,43.f,0,true);
}

void UArcadeFX::Smolder(FVector Top,float DeltaSeconds,float Strength)
{
    if (!Pool || DeltaSeconds<=0.f) return;
    auto& FX=*Pool;
    // Flames over the rim and a column of smoke, kept while the drum is near.
    const int32 Key=0x40000000|((int32(Top.X/50.)&0x7FFF)<<14)|(int32(Top.Y/50.)&0x3FFF);
    Keep(Key,1,Top-FVector(0.,0.,12.),.3f*Strength);
    Keep(Key^0x20000000,0,Top+FVector(0.,0.,30.),.6f*Strength);
    FX.SmokeBudget=FMath::Min(FX.SmokeBudget+DeltaSeconds*3.4f*Strength,4.f);
    while (FX.SmokeBudget>=1.f)
    {
        FX.SmokeBudget-=1.f;
        if (FX.Mist.Num()>=DniproEffects::MaxClouds-40) break;
        // Wet plastic and rags: dense, dirty grey, rising slowly and bending
        // with the breeze over the yard.
        const float Grey=FX.Rand(.11f,.24f);
        FX.Sprite(FX.Random.RandRange(0,7),Top+FVector(FX.Rand(-9.f,9.f),FX.Rand(-9.f,9.f),FX.Rand(4.f,18.f)),
            FVector(FX.Rand(-9.f,9.f),FX.Rand(-9.f,9.f),FX.Rand(38.f,72.f)),
            FLinearColor(Grey,Grey*.97f,Grey*.93f,FX.Rand(.24f,.4f)),
            FX.Rand(42.f,78.f),FX.Rand(5.f,8.5f),.5f,18.f,0,true);
        if (FX.Random.FRand()<.5f)
            FX.Sprite(8+FX.Random.RandRange(0,3),Top+FVector(FX.Rand(-8.f,8.f),FX.Rand(-8.f,8.f),FX.Rand(-2.f,8.f)),
                FVector(FX.Rand(-6.f,6.f),FX.Rand(-6.f,6.f),FX.Rand(30.f,62.f)),
                FLinearColor(1.f,FX.Rand(.42f,.62f),.16f,FX.Rand(.45f,.8f)),
                FX.Rand(14.f,28.f),FX.Rand(.3f,.55f),2.2f,36.f);
    }
}

void UArcadeFX::RubbleImpact(FVector Origin, float Weight01)
{
    if (!Pool || Weight01 <= 0.f) return;
    auto& FX = *Pool;
    const float W = DniproEffects::Unit(Weight01);
    const float K = .46f + W*.65f;
    const float Phase = FX.Rand(-UE_PI,UE_PI);
    // Each contact gets a low skirt of coarser dust and a thinner,
    // slower cloud. Stagger their starts to avoid synchronised rings.
    const int32 Count = W > .65f ? 4 : 3;
    for (int32 I = 0; I < Count; ++I)
    {
        const float Angle = Phase + I*2.4f + FX.Rand(-.26f,.26f);
        const FVector Along(FMath::Cos(Angle), FMath::Sin(Angle), 0.);
        const bool Haze = I == Count - 1;
        const FVector Offset = Along*FX.Rand(3.f,33.f)*K + FVector(0.,0., Haze ? 34. : 13.);
        const FVector V = Along*FX.Rand(128.f,307.f)*K*(Haze?.38f:1.f)
            + FVector(0.,0., FX.Rand(39.f,88.f)*K*(Haze?1.7f:1.f));
        const float Tone = FX.Rand(.27f,.42f);
        const float Density = (.25f+.22f*W)*(Haze?.63f:1.f);
        FX.Sprite(FX.Random.RandRange(0,7), Origin+Offset, V,
            FLinearColor(Tone,Tone*.85f,Tone*.69f,Density),
            K*FX.Rand(96.f,151.f)*(Haze?1.45f:1.f),
            Haze?FX.Rand(2.2f,3.2f):FX.Rand(1.22f,1.93f),
            Haze?1.21f:1.85f, Haze?15.f:3.f, I*.038f, true);
    }
    const int32 CountChips = W > .68f ? 5 : W > .32f ? 3 : 2;
    for (int32 I = 0; I < CountChips; ++I)
    {
        const FVector Along = FX.Random.VRand().GetSafeNormal2D();
        const FVector V = Along*FX.Rand(72.f,338.f)*K + FVector(0.,0.,FX.Rand(91.f,263.f)*K);
        const FVector P = Origin + Along*FX.Rand(2.f,24.f) + FVector(0.,0.,12.);
        FX.Chip(P, V, 8.6f, FX.Rand(3.5f,9.3f)*K, FX.Rand(2.96f,5.21f), false, I%3==0);
    }
}

void UArcadeFX::ResetSetEffects()
{
    if (!Pool) return;
    auto& FX = *Pool;
    // Used on resets and map changes, not on individual fragment impacts.
    FX.Mist.Reset();
    FX.Hot.Reset();
    FX.Chips.Reset();
    FX.Glass.Reset();
    FX.Leaves.Reset();
    FX.LeafBudget=FX.GritBudget=0.f;
    FX.DustBudget = FX.StoneBudget = FX.AudioDelay = FX.IdleDelay = FX.PlumeDelay = 0.f;
    for (auto& Flash : FX.Flash) Flash.Time = 0.f;
    for (auto& Layer : Layers) if (Layer) Layer->SetVisibility(false);
    for (auto& Light : Lights) if (Light) Light->SetVisibility(false);
    for (const auto& Sound : FX.Impacts)
        if (Sound.IsValid()) Sound->FadeOut(.05f,0.f);
    FX.Impacts.Reset();
}

void UArcadeFX::Burst(FVector WorldOrigin, float Scale)
{
    if (!Pool) return;
    auto& FX = *Pool;
    const float K = FMath::Clamp(Scale*.87f, .25f, 2.5f);
    const float Floor = FMath::Min(static_cast<float>(WorldOrigin.Z), 11.f);
    const FVector Up = FVector::UpVector;
    const FVector Origin = WorldOrigin + Up*(54.f*K);
    // Staggered pockets of warm light give way to coiling smoke. Each
    // pocket has its own lifetime and a shared, light crosswind.
    FX.Sprite(12, Origin, Up*20., FLinearColor(1.f,.67f,.27f,.72f), 383.f*K, .145f, 0, 0);
    for (int32 I = 0; I < 13; ++I)
    {
        FVector Out = FX.Random.VRand();
        Out.Z = FMath::Abs(Out.Z) * 1.45 + .14;
        const FVector P = Origin + Out*(K*FX.Rand(18.f,81.f));
        const float Delay = FX.Rand(0, .16f);
        FX.Sprite(FX.Random.RandRange(8,11), P, Out*(K*FX.Rand(127.f,368.f)),
            FLinearColor(1.f,.43f,.081f,.80f), K*FX.Rand(91.f,177.f), FX.Rand(.34f,.71f),
            3.2f, 231.f*K, Delay);
        const float Grey = FX.Rand(.07f,.23f);
        FX.Sprite(FX.Random.RandRange(0,7), P, Out*(K*FX.Rand(126.f,245.f)),
            FLinearColor(Grey, Grey*.97f, Grey*.91f, .63f), K*FX.Rand(131.f,241.f),
            FX.Rand(2.81f,4.43f), .87f, 121.f*K, Delay+.09f);
    }
    for (int32 I = 0; I < 16; ++I)
    {
        const float A = I*.392699f + FX.Rand(-.12f, .12f);
        const FVector Along(FMath::Cos(A), FMath::Sin(A), 0.);
        const FVector Ground(WorldOrigin.X, WorldOrigin.Y, Floor+32.f*K);
        FX.Sprite(FX.Random.RandRange(0,7), Ground+Along*71.f*K,
            Along*FX.Rand(340.f,690.f)*K + Up*81.f, FLinearColor(.45f,.36f,.263f,.51f),
            FX.Rand(126.f,202.f)*K, FX.Rand(1.5f,2.55f), 1.9f, 31.f, FX.Rand(0,.132f), true);
    }
    for (int32 I = 0; I < 74; ++I)
    {
        FVector V = FX.Random.VRand()*FX.Rand(380.f,1080.f);
        V.Z = FMath::Abs(V.Z)+89.f;
        const bool Float = I%3 == 0;
        FX.Sprite(Float ? 12 : 13, Origin, V*K, FLinearColor(1.f,.32f,.043f,.94f),
            FX.Rand(2.4f,6.6f)*K, Float ? FX.Rand(.95f,2.2f) : FX.Rand(.22f,.76f),
            Float ? 2.4f : 1.42f, Float ? 80.f : -545.f, FX.Rand(0,.25f));
    }
    for (int32 I = 0; I < 24; ++I)
    {
        FVector V = FX.Random.VRand()*FX.Rand(177.f,464.f);
        V.Z = FMath::Abs(V.Z)+FX.Rand(86.f,244.f);
        FX.Chip(Origin + FX.Random.VRand()*(36.f*K), V*K, Floor, K*FX.Rand(4.f,16.f), FX.Rand(2.f,4.15f), false);
    }
    const int32 Slot = FX.NextLight++ % DniproEffects::FlashCount;
    FX.Flash[Slot] = {1.f, K};
    UPointLightComponent* Light = Lights[Slot].Get();
    Light->SetWorldLocation(Origin + Up*(80.f*K));
    Light->SetLightColor(FLinearColor(1.f,.38f,.092f), false);
    Light->SetAttenuationRadius(962.f*K);
    Light->SetIntensity(43.f);
    Light->SetVisibility(true);
    if (FX.AudioDelay <= 0 && GetWorld()->AllowAudioPlayback())
    {
        FX.AudioDelay = .135f;
        USoundWaveProcedural* Sound = NewObject<USoundWaveProcedural>(this);
        Sound->SetSampleRate(DniproEffects::Rate);
        Sound->NumChannels = 1;
        Sound->Duration = 2.f;
        Sound->SetNumFrames(FX.Samples.Num());
        Sound->QueueAudio(reinterpret_cast<const uint8*>(FX.Samples.GetData()),
            FX.Samples.Num()*static_cast<int32>(sizeof(int16)));
        if (UAudioComponent* Audio = UGameplayStatics::SpawnSoundAtLocation(
                this, Sound, WorldOrigin, FRotator::ZeroRotator, .69f, 1.f, 0.f, Falloff.Get()))
        {
            FX.Impacts.RemoveAllSwap([](const TWeakObjectPtr<UAudioComponent>& S){return !S.IsValid();});
            FX.Impacts.Add(Audio);
            Audio->StopDelayed(2.f);
        }
    }
}

namespace DniproEffects
{
static void Ambient(FDniproFXPool& FX, FVector Eye, float Dt)
{
    FX.PlumeDelay -= Dt;
    if (FX.PlumeDelay > 0) return;
    FX.PlumeDelay = FX.Rand(.18f,.29f);
    // Roof caps from _cottage in src/garages.py, in local scene centimetres.
    const FVector Caps[] = {
        {-85756,72443,702}, {-91929,74141,681}, {-59170,64984,704},
        {-59279,57846,704}, {-61604,49359,682}, {-64020,40576,622}
    };
    int32 Index = 0;
    for (const FVector& Cap : Caps)
    {
        ++Index;
        if ((Cap-Eye).SizeSquared() > 20000.*20000.) continue;
        const float Density = Unit(.38f+.61f*FMath::Sin(FX.Clock*.39f+Index*1.57f));
        if (Density < .08f) continue;
        const FVector V(FX.Rand(44.f,78.f),FX.Rand(-37.f,-11.f),FX.Rand(56.f,90.f));
        FX.Sprite(FX.Random.RandRange(0,7), Cap+FVector(0,0,7), V,
            FLinearColor(.38f,.39f,.4f,.29f*Density), FX.Rand(107.f,143.f), FX.Rand(4.1f,6.4f),
            .26f, 13.f, 0, true);
    }
}

static void StepSprites(TArray<FSprite>& Set, FBatch& Batch, float Dt, float Clock,
                        const FVector& Eye, const FVector& Right, const FVector& Up, const FVector& Normal)
{
    Batch.Clear();
    for (int32 I = Set.Num()-1; I >= 0; --I)
    {
        FSprite& S = Set[I];
        S.Age += Dt;
        if (S.Age >= S.Life)
        {
            Set.RemoveAtSwap(I, 1, EAllowShrinking::No);
            continue;
        }
        if (S.Age < 0) continue;
        const float Used = FMath::Min(Dt, S.Age);
        const bool Suspended = S.Tile < 8;
        const FVector Wind=Suspended?Breeze(S.P,Clock)*(S.Dust?.88:1.32):FVector::ZeroVector;
        S.V += (Wind-S.V)*(1.f-FMath::Exp(-Used*S.Drag));
        S.V.Z += Used*S.Rise;
        S.P += S.V*Used;
        S.Rotation += S.Spin*Used;
        S.Depth = static_cast<float>(FVector::DotProduct(Eye-S.P,Normal));
    }
    // ProcMesh sorts components, not the quads inside each section.
    if (!Set.IsEmpty() && Set[0].Tile < 8)
        Set.Sort([](const FSprite& A, const FSprite& B){ return A.Depth > B.Depth; });

    for (const FSprite& S : Set)
    {
        if (S.Age < 0 || S.Depth < 5.f) continue;
        const float T = S.Age/S.Life;
        FLinearColor Color = S.Tint;
        float Radius = S.Size;
        if (S.Tile < 8)
        {
            Radius *= (S.Dust?.29f:.16f) + .84f*(1.f-FMath::Square(1.f-T));
            Color.A *= Smooth(T*(S.Dust?22.f:11.f))*Smooth((1.f-T)*1.56f);
            if (!S.Dust)
            {
                const float Heat = FMath::Square(Unit(1.f-S.Age*1.56f));
                Color.R += .52f*Heat;
                Color.G += .085f*Heat;
                Color.B += .012f*Heat;
            }
        }
        else if (S.Tile < 12)
        {
            Radius *= .26f + .74f*Smooth(T*1.76f);
            Color.A *= Smooth(T*8.f) * Smooth((1.f-T)*1.51f);
            Color.G *= FMath::Square(1.f-T);
            Color.B *= FMath::Square(1.f-T);
        }
        else Color.A *= FMath::Square(1.f-T);

        Color.A *= Smooth(S.Depth/FMath::Max(28.f, Radius*.76f));
        if (Color.A < .004f) continue;
        float Sn, Cs;
        FMath::SinCos(&Sn, &Cs, S.Rotation);
        FVector Across = (Right*Cs + Up*Sn)*Radius;
        FVector Vertical = (Up*Cs - Right*Sn)*Radius;
        if (S.Tile == 13)
        {
            const FVector Projected = S.V - Normal*FVector::DotProduct(Normal,S.V);
            const auto Direction = Projected.GetSafeNormal();
            Across = FVector::CrossProduct(Direction, Normal)*Radius;
            Vertical = Direction*(Radius + Projected.Size()*.022);
        }
        const double U = (S.Tile%4 + .006)*.25, V = (S.Tile/4 + .006)*.25;
        const FColor Packed = Color.ToFColor(false);
        Batch.Vertex(S.P-Across+Vertical,Normal,FVector2D(U,V),Packed);
        Batch.Vertex(S.P+Across+Vertical,Normal,FVector2D(U+.247,V),Packed);
        Batch.Vertex(S.P+Across-Vertical,Normal,FVector2D(U+.247,V+.247),Packed);
        Batch.Vertex(S.P-Across-Vertical,Normal,FVector2D(U,V+.247),Packed);
    }
}

static void FloatSeeds(FDniproFXPool& FX,float Dt,const FVector& Eye,
                       const FVector& Right,const FVector& Up,const FVector& Forward)
{
    auto& Batch=FX.Buffers[Glow];
    auto& R=FX.WindStream;
    const FVector Sun=FX.Sun.IsValid()?-FX.Sun->GetActorForwardVector():FVector(-.63,.38,.67);
    const float TowardSun=Smooth(float(FVector::DotProduct(Sun,Forward))+.06f);
    const FVector Cross=FVector::CrossProduct(Sun,FVector::UpVector).GetSafeNormal();
    const FVector Lift=FVector::CrossProduct(Cross,Sun);
    while (FX.Motes.Num()<MaxMotes)
    {
        auto& Seed=FX.Motes.AddDefaulted_GetRef();
        Seed.Age=Seed.Life=0.f;
    }
    for (auto& S:FX.Motes)
    {
        S.Age+=Dt;
        // Particles stay in world space, including while the camera pans.
        const FVector Offset=S.P-Eye;
        if (S.Age>=S.Life || Offset.SizeSquared()>2190.*2190. ||
            FVector::DotProduct(Offset,Forward)<-150.)
        {
            const float D=R.FRandRange(290.f,1700.f);
            S.P=Eye+(Forward+Right*R.FRandRange(-1.16f,1.16f)+Up*R.FRandRange(-.58f,.58f))*D;
            S.P.Z=FMath::Max(32.,S.P.Z);
            S.Age=0.f;
            S.Life=R.FRandRange(3.f,7.2f);
            S.Phase=R.FRandRange(-UE_PI,UE_PI);
            S.Fluff=R.FRand()<.21f;
            S.Radius=S.Fluff?R.FRandRange(1.25f,2.28f):R.FRandRange(.42f,1.12f);
        }
        const float Pulse=FMath::Sin(FX.Clock*2.21f+S.Phase);
        const FVector Wind=Breeze(S.P,FX.Clock);
        S.P+=(Wind+FVector(3.*Pulse,7.*Pulse,(S.Fluff?-8.:-1.5)+3.*Pulse))*Dt;
        const float Depth=float(FVector::DotProduct(S.P-Eye,Forward));
        if (Depth<65.f || S.P.Z<16.) continue;
        // Vary brightness across the sun's rays, never along their length.
        const float X=float(FVector::DotProduct(S.P,Cross))*.019f;
        const float Y=float(FVector::DotProduct(S.P,Lift))*.022f;
        const float Light=Smooth(.38f+.52f*FMath::Cos(X)+.36f*FMath::Sin(Y+.7f*X));
        const float Range=Smooth((Depth-65.f)/128.f)*Smooth((1740.f-Depth)/830.f);
        const float Fade=Smooth(S.Age*4.f)*Smooth((S.Life-S.Age)*1.7f);
        const float Alpha=Range*Fade*(.022f+Light*(.09f+.15f*TowardSun))*(.82f+.18f*Pulse);
        if (Alpha<.006f) continue;
        const auto Tint=FLinearColor(1.f,.91f,.68f,Alpha).ToFColor(false);
        const float Angle=S.Phase+FX.Clock*.63f+Pulse*.34f;
        const float Size=S.Radius+.28f*Smooth((202.f-Depth)/124.f);
        const FVector W=(Right*FMath::Cos(Angle)+Up*FMath::Sin(Angle))*Size;
        const FVector H=(Up*FMath::Cos(Angle)-Right*FMath::Sin(Angle))*Size;
        const double U=S.Fluff?.7515:.5015;
        Batch.Vertex(S.P-W+H,-Forward,{U,.7515},Tint);
        Batch.Vertex(S.P+W+H,-Forward,{U+.247,.7515},Tint);
        Batch.Vertex(S.P+W-H,-Forward,{U+.247,.9985},Tint);
        Batch.Vertex(S.P-W-H,-Forward,{U,.9985},Tint);
    }
}

static void StepLeaves(FDniproFXPool& FX,float Dt)
{
    auto& Batch=FX.Buffers[Stone];
    for (int32 I=FX.Leaves.Num()-1;I>=0;--I)
    {
        auto& L=FX.Leaves[I];
        L.Age+=Dt;
        if (L.Age>=L.Life)
        {
            FX.Leaves.RemoveAtSwap(I,1,EAllowShrinking::No);
            continue;
        }
        if (!L.Settled)
        {
            const float Drift=L.Phase+L.Age*6.1f;
            const FVector Eddy=L.Side*(FMath::Cos(Drift)*130.f)+FVector(0.,0.,82.*FMath::Sin(Drift));
            const FVector Flow=Breeze(L.P,FX.Clock)+Eddy*FMath::Exp(-L.Age*1.14f);
            L.V+=(Flow-L.V)*(1.f-FMath::Exp(-Dt*2.7f));
            L.V.Z-=Dt*198.f;
            L.P+=L.V*Dt;
            if (L.P.Z<=L.Z+.65)
            {
                L.P.Z=L.Z+.65;
                L.Settled=true;
            }
        }
        const float Spin=L.Phase+L.Spin*FMath::Min(1.7f,L.Age);
        const double Airborne=FMath::Clamp((L.P.Z-L.Z-.65)/13.,0.,1.);
        const FQuat Rotation=FQuat(FVector::UpVector,L.Phase+Airborne*Spin*.42)
            *FQuat(FVector::ForwardVector,Airborne*Spin)
            *FQuat(FVector::RightVector,Airborne*.87*FMath::Sin(Spin*.72f));
        const float Size=L.Length*Smooth((L.Life-L.Age)*2.1f);
        const FVector X=Rotation.GetAxisX()*Size;
        const FVector Y=Rotation.GetAxisY()*(Size*.49f);
        const FVector N=Rotation.GetAxisZ();
        const FVector Curl=N*(Size*.115f);
        const auto A=L.Color.ToFColor(false);
        const auto B=(L.Color*.63f).ToFColor(false);
        const FVector Rim[]={L.P+X,L.P+Y+X*.08+Curl,L.P-X*.81,L.P-Y+Curl-X*.14};
        for (int32 J=0;J<4;++J)
        {
            Batch.Vertex(L.P,N,{0.,0.},A);
            Batch.Vertex(Rim[(J+1)%4],N,{0.,0.},J<2?A:B);
            Batch.Vertex(Rim[J],N,{0.,0.},B);
        }
    }
}

static void StepChips(FDniproFXPool& FX, float Dt)
{
    auto& Batch = FX.Buffers[Stone];
    Batch.Clear();
    for (int32 I = FX.Chips.Num()-1; I >= 0; --I)
    {
        FChip& C = FX.Chips[I];
        C.Age += Dt;
        if (C.Age >= C.Life)
        {
            FX.Chips.RemoveAtSwap(I,1,EAllowShrinking::No);
            continue;
        }
        const float Shrink = Smooth((C.Life-C.Age)*5.4f);
        const double Ground = C.Ground+C.Extent.Z*Shrink;
        if (C.Hops < 3)
        {
            const int32 Steps = FMath::Max(1,FMath::CeilToInt(90.f*Dt));
            const float Delta = Dt/Steps;
            for (int32 N = 0; N < Steps && C.Hops < 3; ++N)
            {
                C.V.Z -= 981.f*Delta;
                C.P += C.V*Delta;
                C.Angle += C.Angular*Delta;
                if (C.P.Z <= Ground && C.V.Z < 0)
                {
                    C.P.Z = Ground;
                    C.V *= .68;
                    C.V.Z *= -.49;
                    C.Angular *= .54f;
                    ++C.Hops;
                    if (C.V.Z < 29.) C.Hops = 3;
                }
            }
        }
        else C.P.Z = Ground;
        const FQuat Q(C.Axis,C.Angle);
        const FVector X = Q.GetAxisX() * C.Extent.X * Shrink;
        const FVector Y = Q.GetAxisY() * C.Extent.Y * Shrink;
        const FVector Z = Q.GetAxisZ() * C.Extent.Z * Shrink;
        if (C.Brick)
        {
            // Keep rotated corners above the paving when a chip settles.
            const double Clearance = FMath::Abs(X.Z) + FMath::Abs(Y.Z) + FMath::Abs(Z.Z);
            const FVector Center(C.P.X,C.P.Y,FMath::Max(C.P.Z,C.Ground+Clearance));
            const FVector Foot[] = {Center-X-Y, Center+X-Y, Center+X*.64+Y, Center-X+Y};
            auto Quad = [&](FVector A,FVector B,FVector D,FVector E, float Tone)
            {
                const FVector N = FVector::CrossProduct(B-A,D-A).GetSafeNormal();
                const FColor Color = (C.Tint*Tone).ToFColor(false);
                for (const auto& P : {A,D,B,A,E,D})
                    Batch.Vertex(P,N,FVector2D::ZeroVector,Color);
            };
            Quad(Foot[0]+Z,Foot[1]+Z,Foot[2]+Z,Foot[3]+Z,1.15f);
            Quad(Foot[3]-Z,Foot[2]-Z,Foot[1]-Z,Foot[0]-Z,.76f);
            for (int32 J = 0; J<4; ++J)
            {
                const int32 Next = (J+1)%4;
                Quad(Foot[J]-Z,Foot[Next]-Z,Foot[Next]+Z,Foot[J]+Z,J==1?1.46f:.91f);
            }
            continue;
        }
        const FVector Edge[] = {C.P+X, C.P+Y+X*.13, C.P-X*.81, C.P-Y};
        for (int32 J = 0; J < 4; ++J)
        {
            auto Face = [&](FVector A,FVector B,FVector D)
            {
                const FVector Normal = FVector::CrossProduct(D-A,B-A).GetSafeNormal();
                const FColor Tone = C.Tint.ToFColor(false);
                for (const auto& P : {A,B,D}) Batch.Vertex(P,Normal,FVector2D::ZeroVector,Tone);
            };
            Face(C.P+Z,Edge[(J+1)%4],Edge[J]);
            Face(C.P-Z,Edge[J],Edge[(J+1)%4]);
        }
    }
}

// Thin triangular splinters share the opaque chip batch. A view-dependent
// highlight reuses the existing additive sprite atlas and its draw call.
static void StepGlass(FDniproFXPool& FX, float Dt, const FVector& Eye,
                      const FVector& Right, const FVector& Up)
{
    FBatch& Batch = FX.Buffers[Stone];
    FBatch& Highlights = FX.Buffers[Glow];
    constexpr double Floor = 8.75;
    const FVector Sky = FVector(-.53,.27,.80).GetSafeNormal();
    for (int32 I=FX.Glass.Num()-1; I>=0; --I)
    {
        FShard& S = FX.Glass[I];
        S.Age += Dt;
        if (S.Age >= S.Life)
        {
            FX.Glass.RemoveAtSwap(I,1,EAllowShrinking::No);
            continue;
        }
        if (S.Age <= 0.f) continue;
        const float Used = FMath::Min(Dt,S.Age);
        if (S.Hops < 2)
        {
            const int32 Count = FMath::Max(1,FMath::CeilToInt(Used*90.f));
            const float Step = Used/Count;
            for (int32 J=0; J<Count && S.Hops<2; ++J)
            {
                S.V *= FMath::Exp(-Step*.57f);
                S.V.Z -= Step*981.f;
                S.P += S.V*Step;
                if (S.P.Z <= Floor && S.V.Z < 0.)
                {
                    S.P.Z = Floor;
                    S.V *= .59;
                    S.V.Z *= -.38;
                    ++S.Hops;
                    if (S.V.Z < 34.) S.Hops = 2;
                }
            }
        }
        else
        {
            S.V.Z = 0.;
            S.V *= FMath::Exp(-8.f*Used);
            S.P += S.V*Used;
        }
        const bool Moving = S.Hops<2;
        const FQuat Q = Moving ? FQuat(S.Axis,S.Spin*S.Age)*S.Initial
                               : FQuat(FVector::UpVector, S.Spin);
        const float Size = Smooth((S.Life-S.Age)*3.6f);
        const FVector U = Q.GetAxisX()*(S.Length*Size);
        const FVector V = Q.GetAxisY()*(S.Width*Size);
        const FVector N = Q.GetAxisZ();
        const FVector ToEye = (Eye-S.P).GetSafeNormal();
        const float Halfway = float(FMath::Abs(FVector::DotProduct(N,(ToEye+Sky).GetSafeNormal())));
        const float Flash = Moving ? Smooth((Halfway-.916f)*11.92f) : 0.f;
        const float Shine = .14f+.25f*float(FMath::Abs(N.Z))+.61f*Flash;
        const auto Body = FLinearColor(.61f*Shine,.86f*Shine,Shine).ToFColor(false);
        const auto Edge = FLinearColor(Shine,Shine,Shine).ToFColor(false);
        const FVector Apex = S.P+U;
        Batch.Vertex(Apex,N,FVector2D::ZeroVector,Edge);
        Batch.Vertex(S.P-U*.65-V*.63,N,FVector2D::ZeroVector,Body);
        Batch.Vertex(S.P+U*S.Skew+V,N,FVector2D::ZeroVector,Body);
        if (Flash>.07f)
        {
            const FVector H = Right*(S.Length*1.48f);
            const FVector T = Up*(S.Length*1.07f);
            const auto Light = FLinearColor(.86f,.95f,1.f,Flash*.46f).ToFColor(false);
            // Tile 12 holds a soft highlight on the fourth atlas row.
            Highlights.Vertex(Apex-H+T,ToEye,{.0015,.7515},Light);
            Highlights.Vertex(Apex+H+T,ToEye,{.2485,.7515},Light);
            Highlights.Vertex(Apex+H-T,ToEye,{.2485,.9985},Light);
            Highlights.Vertex(Apex-H-T,ToEye,{.0015,.9985},Light);
        }
    }
}
}

void UArcadeFX::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    // Kept fires and plumes whose owners stopped calling burn out.
    if (Kept.Num())
    {
        const double Now=GetWorld()?GetWorld()->GetTimeSeconds():0.;
        for (auto It=Kept.CreateIterator();It;++It)
        {
            auto& K=It.Value();
            if (!K.Source.IsValid()) { It.RemoveCurrent(); continue; }
            if (Now-K.Seen>1.5)
            {
                K.Source->Deactivate();
                if (Now-K.Seen>12.) { K.Source->DestroyComponent(); It.RemoveCurrent(); }
            }
        }
    }
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    if (!Pool || DeltaTime <= 0) return;
    APlayerCameraManager* Camera = UGameplayStatics::GetPlayerCameraManager(this, 0);
    if (!Camera) return;
    const float Dt = FMath::Min(DeltaTime,.1f);
    if (auto& Mark=Pool->Rubber; Mark.Dirty && Streaks)
    {
        if (Mark.Built) Streaks->UpdateMeshSection(0,Mark.Positions,Mark.Normals,Mark.UV,Mark.Colors,Mark.Tangents);
        else
        {
            TArray<int32> Indices;
            for (int32 I=0;I<Mark.Positions.Num();I+=4) Indices.Append({I,I+1,I+2,I,I+2,I+3});
            Streaks->CreateMeshSection(0,Mark.Positions,Indices,Mark.Normals,Mark.UV,Mark.Colors,Mark.Tangents,false);
        }
        Mark.Built=true;
        Mark.Dirty=false;
    }
    auto& FX = *Pool;
    FX.Clock += Dt;
    FX.AudioDelay = FMath::Max(0.f, FX.AudioDelay-Dt);
    const FVector Eye = Camera->GetCameraLocation();
    const FQuat CameraQ = Camera->GetCameraRotation().Quaternion();
    const FVector Right = CameraQ.GetAxisY(), Up = CameraQ.GetAxisZ(), Normal = -CameraQ.GetAxisX();
    DniproEffects::Ambient(FX, Eye, Dt);
    DniproEffects::StepSprites(FX.Mist, FX.Buffers[0], Dt, FX.Clock, Eye, Right, Up, Normal);
    DniproEffects::StepSprites(FX.Hot, FX.Buffers[1], Dt, FX.Clock, Eye, Right, Up, Normal);
    DniproEffects::StepChips(FX, Dt);
    DniproEffects::StepLeaves(FX,Dt);
    DniproEffects::FloatSeeds(FX,Dt,Eye,Right,Up,-Normal);
    DniproEffects::StepGlass(FX, Dt, Eye, Right, Up);
    for (int32 I = 0; I < Layers.Num(); ++I)
        FX.Buffers[I].Submit(Layers[I].Get(), I != DniproEffects::Stone);
    for (int32 I = 0; I < Lights.Num(); ++I)
    {
        DniproEffects::FFlash& Flash = FX.Flash[I];
        if (Flash.Time <= 0) continue;
        Flash.Time -= Dt;
        if (Flash.Time <= 0)
        {
            Lights[I]->SetVisibility(false);
            continue;
        }
        const float Age = 1.f-Flash.Time;
        const float Flicker = .93f + .07f * FMath::Sin(46.f*Age);
        Lights[I]->SetIntensity((34.f*FMath::Exp(-13.f*Age) + 12.f*Flash.Time)*Flicker);
    }
}

UNiagaraComponent* UArcadeFX::Spawn(int32 System,FVector Where,FRotator Turn,float Scale) const
{
    if (!Systems.IsValidIndex(System) || !Systems[System] || !GetWorld()) return nullptr;
    return UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),Systems[System],Where,Turn,FVector(Scale),
        true,true,ENCPoolMethod::AutoRelease);
}

void UArcadeFX::Tracer(FVector From,FVector To)
{
    const FVector Path=To-From;
    if (Path.SizeSquared()<100.*100.) return;
    if (UNiagaraComponent* Trail=Spawn(DniproNiagara::Tracer,From,Path.Rotation()))
    {
        Trail->SetVariableVec3(TEXT("SpawnPosition"),From);
        Trail->SetVariableVec3(TEXT("Hit"),To);
    }
}

void UArcadeFX::Impact(FVector Where,FVector Normal,FVector Dir,int32 Surface,float Amount)
{
    using namespace DniproNiagara;
    const int32 System=Surface==1?Metal:Surface==2?Glass:Surface==3?Wood:Concrete;
    Normal=Normal.GetSafeNormal();
    if (Normal.IsNearlyZero()) Normal=-Dir.GetSafeNormal();
    using DniproNiagara::ImpactScale;
    UNiagaraComponent* Hit=Spawn(System,Where+Normal*1.5,Normal.Rotation(),ImpactScale*FMath::Clamp(Amount,.6f,2.f));
    if (!Hit) return;
    Hit->SetVariableVec3(TEXT("Hit Normal"),Normal);
    Hit->SetVariableVec3(TEXT("Hit Direction"),Dir.GetSafeNormal());
    // Plaster and brick are pale; bare earth and old asphalt dusty brown-grey.
    if (Surface==0) Hit->SetVariableLinearColor(TEXT("Base Color"),FLinearColor(.62f,.58f,.52f));
    if (Surface==4) Hit->SetVariableLinearColor(TEXT("Base Color"),FLinearColor(.36f,.31f,.25f));
}

void UArcadeFX::Keep(int32 Key,int32 Kind,FVector Where,float Strength)
{
    const double Now=GetWorld()?GetWorld()->GetTimeSeconds():0.;
    FKept& K=Kept.FindOrAdd(Key);
    if (!K.Source.IsValid())
    {
        UNiagaraComponent* Made=UNiagaraFunctionLibrary::SpawnSystemAtLocation(GetWorld(),
            Systems.IsValidIndex(Kind?DniproNiagara::Fire:DniproNiagara::Plume)?
                Systems[Kind?DniproNiagara::Fire:DniproNiagara::Plume].Get():nullptr,
            Where,FRotator::ZeroRotator,FVector(1.f),false,true,ENCPoolMethod::None);
        if (!Made) { Kept.Remove(Key); return; }
        K.Source=Made;
    }
    UNiagaraComponent* Source=K.Source.Get();
    // Burning oil and rubber smoke is dark; rubbish in a drum greyer.
    if (Kind==0) Source->SetVariableLinearColor(TEXT("Smoke Color"),Key>=1000 && Key<2000?
        FLinearColor(.05f,.05f,.05f,1.f):FLinearColor(.16f,.155f,.15f,1.f));
    Source->SetWorldLocation(Where);
    Source->SetWorldScale3D(FVector(FMath::Clamp(Strength,.15f,2.f)*(Kind?DniproNiagara::FireScale:DniproNiagara::PlumeScale)));
    if (!Source->IsActive()) Source->Activate(true);
    K.Seen=Now;
}
