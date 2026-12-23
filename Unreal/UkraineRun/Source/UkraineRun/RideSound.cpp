#include "RideSound.h"

#include "DniproPawn.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundWaveProcedural.h"

#include <atomic>

struct FDniproRideAudio
{
    static constexpr int32 SampleRate = 48000;
    // Single-writer scalar controls. The rest of this struct belongs to the
    // audio callback, including its own random stream and filter histories.
    std::atomic<float> Volume{0}, Motor{0}, Car{0}, Speed{0}, Load{0}, Loose{0};
    std::atomic<float> Revs{0}, Skid{0};
    std::atomic<uint32> Footstep{0};

    FRandomStream Rand{43176};
    uint32 SeenSteps = 0;
    float Gain = 0, Drive = 0, Blend = 0, Pace = 0, Throttle = 0, Rough = 0;
    float Phase = 0, PulseRate = 29, Pulse = 0, PulseGain = 1, Variation = 0;
    float Low = 0, Body = 0, Pipe = 0, Average = 0;
    float Air = 0, WindLow = 0, Rub = 0, Roll = 0, Gust = 0;
    float Gravel = 0, GravelLow = 0, GravelBody = 0;
    float Turning = 0, Slide = 0, Pitch = 0, RingA = 0, RingB = 0;
    float Heel = 0, Sole = 0, HeelLow = 0, HeelBody = 0, Brush = 0;
    int32 SoleDelay = 0;
    float LastSample = 0, DcBlock = 0;
    TArray<int16> PCM;

    static float Approach(float& State, float Target, float Rate)
    {
        State += Rate * (Target-State);
        return State;
    }

    float Noise() { return Rand.FRand()*2.f - 1.f; }

    // Combustion is modelled by short, imperfect pressure impulses rather
    // than steady oscillators. The two exhausts have different damping.
    float Engine(float White)
    {
        const float Scooter = 29.f + 52.f*FMath::Sqrt(Pace) + 22.f*Throttle;
        // Four cylinders fire twice a turn: 28 a second idling, 170 near
        // the red line; the gearbox sets the revs (DriveSim::shift).
        const float Saloon = 27.f + 134.f*Turning + 9.f*Throttle;
        const float Target = Scooter + (Saloon-Scooter)*Blend;
        const float Quick = 1.f + 2.f*Blend;
        Approach(PulseRate, Target, Quick*(Target > PulseRate ? .000143f : .000083f));
        Phase += PulseRate*(1.f+Variation) / SampleRate;
        if (Phase >= 1.f)
        {
            Phase -= 1.f;
            Variation = Noise()*(.011f + .032f*(1.f-Pace));
            PulseGain = .92f + .16f*Noise();
            Pulse += PulseGain;
        }
        Pulse *= .986f;
        const float Impulse = Pulse*(.95f+.16f*White);
        Approach(Low, Impulse, .063f-.019f*Blend);
        Approach(Body, Low, .033f-.012f*Blend);
        Approach(Pipe, Body, .044f-.024f*Blend);
        Approach(Average, Pipe, .0023f);
        const float Thrum = Pipe-Average + .14f*(Low-Body);
        return Drive * (.127f+.068f*Throttle+.014f*Pace) * Thrum;
    }

    float Road(float White)
    {
        Approach(Air, White, .076f);
        Approach(WindLow, Air, .010f);
        Approach(Rub, White, .17f);
        Approach(Roll, Rub, .044f);
        Approach(Gust, Noise(), .00028f);
        const float Wind = (Air-WindLow)*Pace*Pace*(.112f+Gust*.87f);
        const float Surface = Roll*Pace*(.091f+.11f*Rough);
        // Flexible rubber over small stones. Short irregular groups grow
        // more frequent on unpaved ground and disappear at a standstill.
        if (Rand.FRand() < (1.1f+47.f*Rough*Rough)*Pace/SampleRate)
            Gravel = (.022f+.1f*Rough)*(.6f+Rand.FRand()*.5f);
        Gravel *= .9978f;
        Approach(GravelLow, White, .37f);
        Approach(GravelBody, GravelLow, .042f);
        return Drive*(Wind+Surface+Gravel*(GravelLow-GravelBody));
    }

    // Rubber sliding on asphalt: noise through a narrow resonance that
    // wanders with the slide.
    float Squeal(float White)
    {
        Approach(Pitch, Noise(), .0011f);
        const float Hz = 640.f + 260.f*Slide + 2600.f*Pitch;
        const float Decay = .9955f, Omega = 2.f*UE_PI*FMath::Clamp(Hz,300.f,1500.f)/SampleRate;
        const float Ring = White*.012f + 2.f*Decay*FMath::Cos(Omega)*RingA - Decay*Decay*RingB;
        RingB = RingA;
        RingA = Ring;
        return Drive*Slide*(1.f-FMath::Min(1.f,1.7f*Rough))*(.17f*Ring + .05f*(Rub-Roll));
    }

    float Feet(float White)
    {
        if (SoleDelay > 0 && --SoleDelay == 0) Sole = .056f + Rough*.042f;
        Heel *= .99927f;
        Sole *= .99945f;
        Approach(HeelLow, White, .061f);
        Approach(HeelBody, HeelLow, .034f);
        Approach(Brush, White, .21f);
        return (1.f-Drive) * (HeelBody*Heel + (Brush-HeelLow)*Sole);
    }

    void Fill(USoundWaveProcedural* Sound, int32 Requested)
    {
        if (Requested <= 0) return;
        const float Level = Volume.load(), Enabled = Motor.load(), Vehicle = Car.load();
        const float Travel = Speed.load(), Gas = Load.load(), Surface = Loose.load();
        const float Spinning = Revs.load(), Slipping = Skid.load();
        const uint32 Step = Footstep.load();
        if (Step != SeenSteps)
        {
            SeenSteps = Step;
            Heel = .23f + Rand.FRand()*.07f;
            SoleDelay = Rand.RandRange(1510,2440);
        }
        PCM.SetNumUninitialized(Requested, EAllowShrinking::No);
        for (int32 I = 0; I < Requested; ++I)
        {
            Approach(Gain, Level, .00075f);
            Approach(Drive, Enabled, .00051f);
            Approach(Blend, Vehicle, .00043f);
            Approach(Pace, Travel, .00051f);
            Approach(Throttle, Gas, .00029f);
            Approach(Rough, Surface, .00036f);
            Approach(Turning, Spinning, .0009f);
            Approach(Slide, Slipping, .0012f);
            const float MotorSample = Engine(Noise());
            const float WheelSample = Road(Noise());
            const float StepSample = Feet(Noise());
            const float Sample = MotorSample + WheelSample + StepSample + Squeal(Noise());
            DcBlock = Sample - LastSample + .9979f*DcBlock;
            LastSample = Sample;
            const float Out = Gain*DcBlock;
            PCM[I] = static_cast<int16>(30000.f * Out/(1.f + 1.7f*FMath::Abs(Out)));
        }
        Sound->QueueAudio(reinterpret_cast<const uint8*>(PCM.GetData()),
            PCM.Num()*static_cast<int32>(sizeof(int16)));
    }
};

URideSound::URideSound()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.TickGroup = TG_PostUpdateWork;
}

void URideSound::BeginPlay()
{
    Super::BeginPlay();
    if (GetNetMode() == NM_DedicatedServer || !GetWorld()->AllowAudioPlayback()) return;
    Audio = MakeShared<FDniproRideAudio, ESPMode::ThreadSafe>();
    Previous = GetOwner()->GetActorLocation();
    auto* Sound = NewObject<USoundWaveProcedural>(this);
    Sound->SetSampleRate(FDniproRideAudio::SampleRate);
    Sound->NumChannels = 1;
    Sound->Duration = INDEFINITELY_LOOPING_DURATION;
    Sound->bLooping = true;
    Sound->VirtualizationMode = EVirtualizationMode::PlayWhenSilent;
    // The delegate retains only the independent DSP block. It remains valid
    // even while the audio renderer drains its last buffer after EndPlay.
    Sound->OnSoundWaveProceduralUnderflow.BindLambda(
        [DSP = Audio](USoundWaveProcedural* Stream, int32 Requested)
        {
            DSP->Fill(Stream, Requested);
        });
    Voice = UGameplayStatics::CreateSound2D(this, Sound, 1.f, 1.f, 0.f, nullptr, false, false);
    if (Voice)
    {
        Voice->SetUISound(false);
        Voice->Play();
    }
}

void URideSound::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
    const ADniproPawn* Pilot = Cast<ADniproPawn>(GetOwner());
    if (!Audio || !Pilot || !Voice || DeltaTime <= 0.f) return;
    const auto& State = Pilot->State;
    const auto& Sim = State.Sim;
    const bool Paused = State.MapOpen || State.Settings;
    const FVector Position = Pilot->GetActorLocation();
    const float Distance = static_cast<float>((Position-Previous).Size2D());
    Previous = Position;
    const float Speed = static_cast<float>(FMath::Abs(Sim.speed));
    const float Limit = Sim.car ? static_cast<float>(Sim.carTop) : 17.4f;
    const float Accel = (Speed-LastSpeed)/FMath::Max(.001f, DeltaTime);
    LastSpeed = Speed;
    Audio->Motor.store(Sim.ride ? 1.f : 0.f);
    Audio->Car.store(Sim.car ? 1.f : 0.f);
    Audio->Speed.store(FMath::Clamp(Speed/Limit, 0.f, 1.f));
    Audio->Load.store(Sim.brake ? 0.f : FMath::Clamp(Accel*.19f, 0.f, 1.f));
    Audio->Loose.store(Loose);
    Audio->Revs.store(FMath::Clamp(static_cast<float>((Sim.rpm-850.)/4950.), 0.f, 1.1f));
    const double Moving = FMath::Clamp((std::hypot(Sim.speed,Sim.slide)-1.5)/3., 0., 1.);
    Audio->Skid.store(Sim.car ? static_cast<float>(FMath::Max(Sim.skid[0],Sim.skid[1])*Moving) : 0.f);
    Audio->Volume.store(Paused ? 0.f : Sim.mode == 2 ? .38f : Sim.mode == 1 ? .89f : .8f);
    if (Paused || Sim.ride || Distance > 140.f || Speed < .1f)
    {
        SinceStep = 0;
        return;
    }
    // Measure actual movement to avoid footsteps against a wall or after a
    // map jump. A longer stride on Shift keeps the cadence in a jogging range.
    SinceStep += Distance;
    const float Stride = FMath::Clamp(62.f + 17.6f*Speed, 68.f, 164.f);
    if (SinceStep >= Stride)
    {
        SinceStep -= Stride;
        Audio->Footstep.fetch_add(1);
    }
}

void URideSound::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (Audio) Audio->Volume.store(0.f);
    if (IsValid(Voice.Get()))
    {
        Voice->Stop();
        Voice->DestroyComponent();
    }
    Voice = nullptr;
    Audio.Reset();
    Super::EndPlay(EndPlayReason);
}
