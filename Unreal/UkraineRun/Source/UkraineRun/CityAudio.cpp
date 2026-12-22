#include "CityAudio.h"

#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "Components/AudioComponent.h"
#include "Dom/JsonObject.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundWaveProcedural.h"

#include <atomic>

namespace DniproCitySound
{
constexpr int32 Rate = 24000;
constexpr float Tick = 1.f / Rate;

static float Smooth(float N)
{
    N = FMath::Clamp(N, 0.f, 1.f);
    return N*N*(3.f-2.f*N);
}

static float Follow(float& State, float Target, float K)
{
    State += K*(Target-State);
    return State;
}

static int16 Quantize(float X)
{
    return int16(32000.f*X/(1.f+FMath::Abs(X)));
}

struct FSide
{
    float Air=0, Rustle=0, Breaker=0, Runoff=0, Swash=0, Tire=0, Pressure=0;
    float TickSound(float Random, float Gust, float Water, float Road)
    {
        Follow(Air,Random,.057f);
        Follow(Rustle,Random,.38f);
        Follow(Breaker,Random,.21f);
        Follow(Runoff,Breaker,.031f);
        Follow(Tire,Random,.047f);
        Follow(Pressure,Tire,.013f);
        Swash *= .9972f;
        if (Random>.9995f) Swash=.10f;
        return Gust*(.056f*Air+.014f*(Rustle-Air)) +
            Water*(.14f*Runoff+(.049f+Swash)*(Breaker-Runoff)) +
            Road*(.064f*Pressure+.024f*(Tire-Pressure));
    }
};

struct FKnot
{
    std::atomic<float> Amount{0}, Pan{0};
    float Gain=0, Side=0;
    void Aim(float V, float X) { Amount.store(V); Pan.store(X); }
    void Track(int32 Frames)
    {
        const float K=1.f-FMath::Exp(-Frames*Tick*16.f);
        Follow(Gain,Amount.load(),K);
        Follow(Side,Pan.load(),K);
    }
};
}

// Owned by the procedural stream for its full lifetime. No map or UObject
// reads from the render callback, even when the pawn is being torn down.
struct FDniproCityBed
{
    std::atomic<float> Level{0}, Trees{0}, Street{0};
    DniproCitySound::FKnot Lake, Tram, Bus;
    DniproCitySound::FSide Left, Right;
    FRandomStream Random{5754};
    float Gain=0, Canopy=0, Road=0, Gust=0, Surge=0, Spray=0;
    float Motor=0, MotorLow=0, Wheels=0, Bearings=0, Body=0, Joint=0, Edge=0;
    int32 ClackIn=0, ReplyIn=0;
    TArray<int16> PCM;

    void Fill(USoundWaveProcedural* Wave,int32 Samples)
    {
        using namespace DniproCitySound;
        if (Samples<=0) return;
        const int32 Count=(Samples+1)/2;
        PCM.SetNumUninitialized(Count*2,EAllowShrinking::No);
        Tram.Track(Count); Bus.Track(Count); Lake.Track(Count);
        const float Master=Level.load(), Leaves=Trees.load(), MainRoad=Street.load();
        for (int32 I=0; I<Count; ++I)
        {
            Follow(Gain,Master,.0011f);
            Follow(Canopy,Leaves,.00042f);
            Follow(Road,MainRoad,.00042f);
            const float A=Random.FRand()*2.f-1.f, B=Random.FRand()*2.f-1.f;
            const float C=Random.FRand()*2.f-1.f, D=Random.FRand()*2.f-1.f;
            // Slowly varying wind and irregular pulses of shore wash.
            Follow(Gust,A,.000024f);
            Follow(Surge,B,.000043f);
            Follow(Spray,Surge,.00046f);
            const float Wind=(.37f+.47f*Canopy)*FMath::Clamp(.84f+Gust*135.f,.27f,1.43f);
            const float Foam=Lake.Gain*FMath::Clamp(.69f+Spray*166.f,.21f,1.5f);

            Follow(Motor,C,.058f);
            Follow(MotorLow,Motor,.028f);
            const float Diesel=Bus.Gain*(.39f*MotorLow+.031f*C);
            Follow(Wheels,D,.23f);
            Follow(Bearings,Wheels,.069f);
            Follow(Body,Bearings,.026f);
            // Two axles passing an uneven rail joint, with a short metal tail.
            if (--ClackIn<=0)
            {
                ClackIn=Random.RandRange(19500,35000);
                ReplyIn=Random.RandRange(4800,8100);
                Joint=.39f;
            }
            if (--ReplyIn==0) Joint=.31f;
            Joint*=.9985f;
            Follow(Edge,Joint*D,.47f);
            const float Rail=Tram.Gain*(.30f*Body+.084f*(Wheels-Body)+.89f*Edge+Joint*Bearings);
            const float Base=Rail+Diesel;
            const float Balance=Rail*Tram.Side+Diesel*Bus.Side;
            PCM[2*I]=Quantize(Gain*(Left.TickSound(A,Wind,Foam*(1.f-Lake.Side),Road)+Base-Balance));
            PCM[2*I+1]=Quantize(Gain*(Right.TickSound(B,Wind,Foam*(1.f+Lake.Side),Road)+Base+Balance));
        }
        Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),PCM.Num()*int32(sizeof(int16)));
    }
};

// Cache short, independently varied one-shots. A moving listener still gets
// Unreal's positional falloff and air absorption as the tails decay.
struct FDniproCitySources
{
    FRandomStream Random{4931};
    TArray<int16> CaveIn[2], Stone[5], Finch[5], Bark[3],Metal,Pop,Thud[3];
    TArray<int16> Shot[4];   // near 0-1, far 2-3: DniproData/Sfx, 24 kHz mono
    TArray<FVector> Crowns;
    TArray<TArray<FVector2D>> Banks;
    const TArray<FDniproTransit>* Transit=nullptr;
    const TArray<FNeighbour>* Locals=nullptr;
    float HabitatIn=0, ChirpIn=1.1f, DogIn=7.1f, ChipIn=0;
    int32 Perch=INDEX_NONE;
    FVector2D Last=FVector2D(-1000.,-1000.);
    bool Studio=false;
    float Noise() { return 2.f*Random.FRand()-1.f; }

    // ArcadeFX already provides the initial air crack. Delay the masonry
    // sound, let it build through the failure and decay into scattered grit.
    void Rubble(TArray<int16>& Clip, bool Large)
    {
        using namespace DniproCitySound;
        const float Span=Large?Random.FRandRange(2.65f,3.36f):Random.FRandRange(.34f,.69f);
        Clip.SetNumUninitialized(int32(Span*Rate));
        float Bass=0, Chest=0, Wall=0, Dust=0, Snap=0, StoneHit=0, DC=0;
        const float Depth=Random.FRandRange(.023f,.038f);
        int32 Knock=Large?Rate/6:8;
        for (int32 I=0;I<Clip.Num();++I)
        {
            const float T=I*Tick;
            const float X=T/Span;
            const float Rise=Large?Smooth((T-.055f)*5.f):Smooth(T*380.f);
            const float Fade=Smooth((1.f-X)*(Large?1.3f:1.16f));
            if (I>=Knock)
            {
                StoneHit=Random.FRandRange(.44f,1.f);
                Knock+=Large?Random.RandRange(1200,5100):Random.RandRange(750,2900);
            }
            StoneHit*=Large?.99933f:.99882f;
            if (Random.FRand()<(7.f+94.f*Fade+90.f*StoneHit)*Tick) Snap=Random.FRandRange(.08f,.43f);
            Snap*=.994f;
            const float W=Noise();
            Follow(Bass,W,Depth);
            Follow(Chest,Bass,.043f);
            Follow(DC,Chest,.004f);
            Follow(Wall,W,.097f);
            Follow(Dust,Noise(),.58f);
            const float Body=(Chest-DC)*(Large?1.53f:1.f)+.28f*(Wall-Bass);
            const float Dry=Snap*Dust+.031f*W;
            const float Sample=Rise*Fade*(Body*(.27f+1.38f*StoneHit)+Dry);
            Clip[I]=Quantize(Sample);
        }
    }

    void Call(TArray<int16>& Clip, bool Dog)
    {
        using namespace DniproCitySound;
        const float Length=Dog?Random.FRandRange(.18f,.37f):Random.FRandRange(.084f,.175f);
        const float Pitch=Dog?Random.FRandRange(132.f,207.f):Random.FRandRange(2490.f,3940.f);
        const float Bend=Random.FRandRange(-.23f,.13f);
        float Phase=0, Throat=0, Mouth=0, Air=0, DC=0, Pulse=0;
        Clip.SetNumUninitialized(int32(Rate*Length));
        for (int32 I=0;I<Clip.Num();++I)
        {
            const float X=float(I)/Clip.Num();
            const float Env=Smooth(X*(Dog?21.f:6.f))*Smooth((1.f-X)*(Dog?1.46f:3.2f));
            const float Sweep=Dog ? 1.f+.32f*Smooth(7.f*X)-.65f*X :
                1.f+X*Bend+.24f*FMath::Sin(4.8f*X)+.058f*FMath::Sin(X*15.4f);
            const float W=Noise();
            Phase+=Tick*Pitch*(Sweep+W*(Dog?.095f:.006f));
            if (Phase>=1.f) { Phase-=1.f; Pulse=Random.FRandRange(.7f,1.3f); }
            if (Dog)
            {
                Pulse*=.925f;
                Follow(Throat,Pulse*(1.f+W*.81f),.34f);
                Follow(Mouth,Throat,.147f);
                Follow(Air,W,.29f);
                Follow(DC,Mouth,.014f);
                Clip[I]=Quantize(Env*(1.75f*(Mouth-DC)+.96f*(Throat-Mouth)+.21f*Air));
            }
            else
            {
                const float Peep=FMath::Sin(2.f*UE_PI*Phase)+.085f*FMath::Sin(4.f*UE_PI*Phase);
                Clip[I]=Quantize(Env*(.22f*Peep+.017f*W));
            }
        }
    }
    void Prepare()
    {
        for (auto& Clip:CaveIn) Rubble(Clip,true);
        for (auto& Clip:Stone) Rubble(Clip,false);
        for (auto& Clip:Finch) Call(Clip,false);
        for (auto& Clip:Bark) Call(Clip,true);
        using namespace DniproCitySound;
        Metal.SetNumUninitialized(Rate);
        Pop.SetNumUninitialized(Rate/4);
        float Low=0,Mid=0,Crusher=0,Tickle=0;
        for (int I=0;I<Rate;++I)
        {
            const float T=float(I)/Rate,N=Noise();
            Follow(Low,N,.04f); Follow(Mid,N,.29f);
            if (I==0 || (T<.31f && Random.FRand()<.002f)) Crusher=1.f;
            if (Random.FRand()<.0042f) Tickle=.34f;
            Crusher*=.995f; Tickle*=.988f;
            const float Tail=FMath::Exp(-4.4f*T);
            Metal[I]=Quantize(Tail*(Low*4.1f+Mid*Crusher*1.57f+(N-Mid)*Tickle*.91f));
            if (I<Pop.Num())
                Pop[I]=Quantize((N*.55f+Mid*2.7f)*FMath::Exp(-56.f*T)+Low*2.2f*FMath::Exp(-19.f*T));
        }
        // A dull blow: a short low body and a soft slap on top.
        for (int32 K=0;K<3;++K)
        {
            auto& Clip=Thud[K];
            Clip.SetNumUninitialized(Rate/5);
            const float Body=Random.FRandRange(70.f,105.f);
            float Slap=0;
            for (int32 I=0;I<Clip.Num();++I)
            {
                const float T=float(I)/Rate;
                Follow(Slap,Noise(),.35f);
                Clip[I]=Quantize(FMath::Sin(2.f*UE_PI*Body*T)*2.4f*FMath::Exp(-30.f*T)+Slap*2.2f*FMath::Exp(-90.f*T));
            }
        }
        const TCHAR* Files[]={TEXT("pm_near_0"),TEXT("pm_near_1"),TEXT("pm_far_0"),TEXT("pm_far_1")};
        for (int32 K=0;K<4;++K)
        {
            TArray<uint8> Bytes;
            if (!FFileHelper::LoadFileToArray(Bytes,*DniproSpace::Path(FString::Printf(TEXT("Sfx/%s.wav"),Files[K]))) ||
                Bytes.Num()<=44) continue;
            // 16-bit mono PCM at the bed's rate, the samples after a 44-byte header.
            Shot[K].SetNumUninitialized((Bytes.Num()-44)/2);
            FMemory::Memcpy(Shot[K].GetData(),Bytes.GetData()+44,Shot[K].Num()*2);
        }
    }
};

UCityAudio::UCityAudio()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void UCityAudio::BindDistrict(const FJsonObject& Data, const TArray<FDniproTransit>& Traffic,
                              const TArray<FNeighbour>& Neighbours)
{
    if (!Sources) return;
    auto& S=*Sources;
    S.Transit=&Traffic;
    S.Locals=&Neighbours;
    S.Crowns.Reset();
    S.Banks.Reset();
    for (const auto& Item:Data.GetArrayField(TEXT("trees")))
    {
        const auto& Spec=Item->AsArray();
        if (Spec.Num()>=3 && Spec[2]->AsNumber()>3.5)
            S.Crowns.Emplace(Spec[0]->AsNumber(),Spec[1]->AsNumber(),Spec[2]->AsNumber()*.65);
    }
    for (const auto& Item:Data.GetArrayField(TEXT("water")))
    {
        auto& Line=S.Banks.AddDefaulted_GetRef();
        for (const auto& Node:Item->AsArray())
        {
            const auto& Pair=Node->AsArray();
            if (Pair.Num()>=2) Line.Emplace(Pair[0]->AsNumber(),Pair[1]->AsNumber());
        }
    }
    S.Perch=INDEX_NONE;
}

void UCityAudio::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode()==NM_DedicatedServer || !GetWorld()->AllowAudioPlayback()) return;
    Sources=MakeShared<FDniproCitySources>();
    Sources->Prepare();
    Falloff=NewObject<USoundAttenuation>(this);
    auto& Curve=Falloff->Attenuation;
    Curve.bAttenuate=true;
    Curve.bSpatialize=true;
    Curve.bAttenuateWithLPF=true;
    Curve.bEnableLogFrequencyScaling=true;
    Curve.LPFRadiusMin=630.f;
    Curve.LPFRadiusMax=6900.f;
    Curve.LPFFrequencyAtMin=11200.f;
    Curve.LPFFrequencyAtMax=1160.f;
    Curve.AttenuationShapeExtents=FVector(600.,0.,0.);
    Curve.FalloffDistance=7600.f;
    Bed=MakeShared<FDniproCityBed,ESPMode::ThreadSafe>();
    auto* Wave=NewObject<USoundWaveProcedural>(this);
    Wave->SetSampleRate(DniproCitySound::Rate);
    Wave->NumChannels=2;
    Wave->Duration=INDEFINITELY_LOOPING_DURATION;
    Wave->bLooping=true;
    Wave->VirtualizationMode=EVirtualizationMode::PlayWhenSilent;
    Wave->OnSoundWaveProceduralUnderflow.BindLambda(
        [DSP=Bed](USoundWaveProcedural* Out,int32 Samples){DSP->Fill(Out,Samples);});
    Voice=UGameplayStatics::CreateSound2D(this,Wave,1.f,1.f,0.f,nullptr,false,false);
    if (Voice)
    {
        Voice->SetUISound(false);
        Voice->Play();
    }
}

void UCityAudio::Emit(const TArray<int16>& PCM,FVector Point,float Level,float Pitch,bool Impact)
{
    auto& Playing=Impact?ActiveImpacts:ActiveWildlife;
    Playing.RemoveAllSwap([](const auto& V){return !V.IsValid() || !V->IsPlaying();});
    if (Playing.Num()>=(Impact?12:4)) return;
    auto* Wave=NewObject<USoundWaveProcedural>(this);
    Wave->SetSampleRate(DniproCitySound::Rate);
    Wave->NumChannels=1;
    Wave->Duration=float(PCM.Num())/DniproCitySound::Rate;
    Wave->SetNumFrames(PCM.Num());
    Wave->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),PCM.Num()*int32(sizeof(int16)));
    if (auto* Sound=UGameplayStatics::SpawnSoundAtLocation(
        this,Wave,Point,FRotator::ZeroRotator,Level,Pitch,0.f,Falloff.Get()))
    {
        Sound->StopDelayed(Wave->Duration/Pitch+.025f);
        Playing.Add(Sound);
    }
}

void UCityAudio::CollapseAudio(FVector Point,float Size01)
{
    if (!Sources) return;
    const float Size=FMath::Clamp(Size01,0.f,1.f);
    Emit(Sources->CaveIn[Sources->Random.RandRange(0,1)],Point,.61f+.38f*Size,1.12f-.29f*Size,true);
}

void UCityAudio::DebrisAudio(FVector Point,float Weight01)
{
    if (!Sources || Sources->ChipIn>0) return;
    const float Strength=FMath::Clamp(Weight01,0.f,1.f);
    Sources->ChipIn=Sources->Random.FRandRange(.048f,.087f);
    Emit(Sources->Stone[Sources->Random.RandRange(0,4)],Point,.19f+.53f*Strength,
         Sources->Random.FRandRange(1.18f,1.36f)-.40f*Strength,true);
}

void UCityAudio::Crash(FVector Point,float Amount)
{
    if (Sources) Emit(Sources->Metal,Point,.29f+Amount*.84f,1.27f-.41f*Amount,true);
}

void UCityAudio::ScreenPop()
{
    if (Sources) Emit(Sources->Pop,GetOwner()->GetActorLocation(),.56f,Sources->Random.FRandRange(.86f,1.09f),true);
}

void UCityAudio::SetEnabled(bool Enabled)
{
    Ambience=Enabled;
    if (!Enabled)
    {
        if (Bed) Bed->Level.store(0.f);
        for (auto& V:ActiveWildlife) if (V.IsValid()) V->FadeOut(.12f,0.f);
    }
}

void UCityAudio::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime,TickType,ThisTickFunction);
    const auto* Pawn=Cast<ADniproPawn>(GetOwner());
    if (!Sources || !Bed || !Pawn) return;
    using namespace DniproCitySound;
    auto& S=*Sources;
    S.ChipIn-=DeltaTime;
    const auto& State=Pawn->State;
    const auto& Sim=State.Sim;
    const FVector2D Here(Sim.x,Sim.y), Right(FMath::Cos(Sim.eye),-FMath::Sin(Sim.eye));
    if (State.Studio!=S.Studio || (Here-S.Last).SizeSquared()>75.*75.)
    {
        for (auto& V:ActiveWildlife) if (V.IsValid()) V->FadeOut(.18f,0.f);
        if (!State.Studio) for (auto& V:ActiveImpacts) if (V.IsValid()) V->FadeOut(.12f,0.f);
        S.HabitatIn=0;
        S.Studio=State.Studio;
        S.Perch=INDEX_NONE;
    }
    S.Last=Here;
    if (!Ambience || State.MapOpen || State.Settings) { Bed->Level.store(0.f); return; }
    Bed->Level.store(Sim.mode==2?.43f:.94f);
    auto Pan=[&](const FVector2D& P){return float(FVector2D::DotProduct((P-Here).GetSafeNormal(),Right));};

    // Positions come from the running bus/tram simulation. Surface and
    // joint noise move to the opposite ear as a vehicle passes.
    float Levels[2]={0,0}, Sides[2]={0,0};
    if (!State.Studio && S.Transit) for (const auto& Unit:*S.Transit)
    {
        const auto& V=Unit.Vehicle;
        const int32 Kind=V.Length>9.?1:0;
        const float D=float((Here-V.Position).Size());
        const float Audible=Smooth(1.f-D/(Kind?96.f:72.f))/(1.f+.053f*D);
        if (Audible>Levels[Kind]) {Levels[Kind]=Audible; Sides[Kind]=Pan(V.Position)*.74f;}
    }
    Bed->Bus.Aim(Levels[0],Sides[0]);
    Bed->Tram.Aim(Levels[1],Sides[1]);

    S.HabitatIn-=DeltaTime;
    S.ChirpIn-=DeltaTime;
    S.DogIn-=DeltaTime;
    if (S.HabitatIn>0) return;
    S.HabitatIn=.19f;

    double Shore2=73.*73.;
    FVector2D Shore=Here;
    for (const auto& Bank:S.Banks)
    {
        if (Bank.Num()<2) continue;
        auto A=Bank.Last();
        for (const auto& B:Bank)
        {
            const auto AB=B-A;
            const double U=FVector2D::DotProduct(Here-A,AB)/FMath::Max(.0001,AB.SizeSquared());
            const auto P=A+AB*FMath::Clamp(U,0.,1.);
            const double D=(P-Here).SizeSquared();
            if (D<Shore2) {Shore2=D; Shore=P;}
            A=B;
        }
    }
    const float Water=Smooth(1.f-float(FMath::Sqrt(Shore2))/73.f);
    Bed->Lake.Aim(Water,Pan(Shore)*.46f);
    int32 Nearby=0;
    for (int32 I=0;I<S.Crowns.Num();++I)
    {
        const auto& P=S.Crowns[I];
        if ((Here-FVector2D(P.X,P.Y)).SizeSquared()>36.*36.) continue;
        ++Nearby;
        if (S.ChirpIn<=0 && S.Random.RandRange(1,Nearby)==1) S.Perch=I;
    }
    Bed->Trees.store(Smooth(Nearby/34.f));
    Bed->Street.store((State.Studio?.17f:.88f)*(1.f-.81f*Water));
    if (State.Studio) return;
    if (S.ChirpIn<=0 && Nearby && S.Crowns.IsValidIndex(S.Perch))
    {
        const auto& P=S.Crowns[S.Perch];
        Emit(S.Finch[S.Random.RandRange(0,4)],DniproSpace::Location(P.X,P.Y,P.Z),
             S.Random.FRandRange(.053f,.118f),S.Random.FRandRange(.89f,1.1f),false);
        S.ChirpIn=S.Random.FRand()<.38f?.23f:S.Random.FRandRange(2.5f,7.2f);
    }
    if (S.DogIn<=0 && S.Locals)
    {
        S.DogIn=S.Random.FRandRange(4.f,8.f);
        for (const auto& N:*S.Locals)
        {
            if (!N.Active || N.Species!=1 || (Here-N.At).SizeSquared()>42.*42.) continue;
            Emit(S.Bark[S.Random.RandRange(0,2)],DniproSpace::Location(N.At.X,N.At.Y,.62),
                 .18f,S.Random.FRandRange(.83f,1.11f),false);
            S.DogIn=S.Random.FRandRange(19.f,43.f);
            break;
        }
    }
}

void UCityAudio::EndPlay(const EEndPlayReason::Type Reason)
{
    if (Bed) Bed->Level.store(0.f);
    for (auto& V:ActiveWildlife) if (V.IsValid()) V->Stop();
    for (auto& V:ActiveImpacts) if (V.IsValid()) V->Stop();
    if (IsValid(Voice.Get())) {Voice->Stop(); Voice->DestroyComponent();}
    Voice=nullptr;
    Falloff=nullptr;
    Sources.Reset();
    Bed.Reset();
    Super::EndPlay(Reason);
}

void UCityAudio::Gunshot(FVector Point,bool Near)
{
    if (!Sources) return;
    const auto& Clip=Sources->Shot[(Near?0:2)+Sources->Random.RandRange(0,1)];
    if (!Clip.IsEmpty()) Emit(Clip,Point,Near?1.f:.8f,Sources->Random.FRandRange(.96f,1.04f),true);
}

void UCityAudio::Thud(FVector Point,float Weight)
{
    if (Sources) Emit(Sources->Thud[Sources->Random.RandRange(0,2)],Point,.35f+.5f*Weight,
                      Sources->Random.FRandRange(.9f,1.1f)-.15f*Weight,true);
}
