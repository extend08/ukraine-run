#include "DniproPawn.h"
#include "Engine/Engine.h"
#include "ContentStreaming.h"
#include "ArcadeFX.h"
#include "DniproDistrict.h"
#include "ShaderCompiler.h"

#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "CityAudio.h"
#include "StreetRadio.h"
#include "Misc/ConfigCacheIni.h"
#include "ProceduralMeshComponent.h"
#include "UnrealClient.h"
#include "DistanceFieldAtlas.h"
#include "MeshCardBuild.h"
#include "Engine/World.h"
#include "HAL/FileManager.h"

void ADniproPawn::Preferences(bool Save)
{
    const TCHAR* Section=TEXT("Dnipro.Controls");
    auto& Sim=State.Sim;
    auto Number=[Save,Section](const TCHAR* Key,double& Value)
    {
        if (Save) GConfig->SetFloat(Section,Key,float(Value),GGameUserSettingsIni);
        else
        {
            float Temp=1;
            if (GConfig->GetFloat(Section,Key,Temp,GGameUserSettingsIni))
                Value=FMath::Clamp(double(Temp),.5,1.6);
        }
    };
    Number(TEXT("Steer"),Sim.steering);
    Number(TEXT("Mouse"),Sim.sensitivity);
    Number(TEXT("Follow"),Sim.follow);
    if (Save)
    {
        GConfig->SetBool(Section,TEXT("Return"),Sim.autoCenter,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
    else GConfig->GetBool(Section,TEXT("Return"),Sim.autoCenter,GGameUserSettingsIni);
}

void ADniproPawn::AudioStatus()
{
    State.RadioPlaying=Radio->IsPlaying();
    State.TrackName=Radio->Title();
    State.RadioLevel=Radio->VolumePercent();
}

void ADniproPawn::AudioPrefs(bool Save)
{
    const TCHAR* Section=TEXT("Dnipro.Audio");
    if (Save)
    {
        if (TestTick>=0 || FilmTick>=0 || Survey>=0 || BreakFrame>=0) return;
        GConfig->SetInt(Section,TEXT("Volume"),Radio->VolumePercent(),GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("Radio"),RadioEnabled,GGameUserSettingsIni);
        GConfig->SetBool(Section,TEXT("City"),State.AmbientOn,GGameUserSettingsIni);
        GConfig->Flush(false,GGameUserSettingsIni);
    }
    else
    {
        int32 Level=30;
        GConfig->GetInt(Section,TEXT("Volume"),Level,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("Radio"),RadioEnabled,GGameUserSettingsIni);
        GConfig->GetBool(Section,TEXT("City"),State.AmbientOn,GGameUserSettingsIni);
        Radio->VolumeStep((FMath::Clamp(Level,0,100)-Radio->VolumePercent())/5);
        CityAudio->SetEnabled(State.AmbientOn);
    }
}

void ADniproPawn::Operate(APlayerController* PC)
{
    auto Tap=[PC](const FKey& Key){ return PC->WasInputKeyJustPressed(Key); };
    auto& Sim=State.Sim;
    if (State.Settings)
    {
        if (Tap(EKeys::P)||Tap(EKeys::Enter)||Tap(EKeys::Escape))
        {
            State.Settings=false;
            Preferences(true);
            return;
        }
        if (Tap(EKeys::Up)) State.Preference=(State.Preference+3)%4;
        if (Tap(EKeys::Down)) State.Preference=(State.Preference+1)%4;
        const int Change=int(Tap(EKeys::Right))-int(Tap(EKeys::Left));
        if (Change)
        {
            double* Values[]={&Sim.steering,&Sim.sensitivity,&Sim.follow};
            if (State.Preference==3) Sim.autoCenter=!Sim.autoCenter;
            else
            {
                auto& Value=*Values[State.Preference];
                Value=FMath::Clamp(Value+.05*Change,.5,1.6);
            }
        }
        return;
    }
    if (State.MapOpen && State.TownsOpen)
    {
        if (Tap(EKeys::M)||Tap(EKeys::Escape)||Tap(EKeys::C)) { State.TownsOpen=false; return; }
        const int32 N=State.Towns.Num();
        const int32 Step=int(Tap(EKeys::Down)||Tap(EKeys::MouseScrollDown))-int(Tap(EKeys::Up)||Tap(EKeys::MouseScrollUp));
        State.TownPick=(N+State.TownPick+Step)%N;
        if (Tap(EKeys::Enter)) MoveTo(State.Towns[State.TownPick].Slug);
        return;
    }
    if (State.MapOpen)
    {
        if (Tap(EKeys::C) && State.Towns.Num()>1)
        {
            State.TownsOpen=true;
            State.TownPick=FMath::Max(0,State.Towns.IndexOfByPredicate([](const FDniproTownName& T){ return T.Slug==DniproSpace::Town(); }));
            return;
        }
        if (Tap(EKeys::M)||Tap(EKeys::Escape)) { State.MapOpen=false; return; }
        int32 N=State.Pins.Num();
        const int32 Delta=int(Tap(EKeys::Down)||Tap(EKeys::MouseScrollDown))-
                          int(Tap(EKeys::Up)||Tap(EKeys::MouseScrollUp))+
                          10*(int(Tap(EKeys::PageDown))-int(Tap(EKeys::PageUp)));
        State.Selected=(N+State.Selected+Delta)%N;
        if (State.JobIndex>=0) return;
        if (Tap(EKeys::Enter)) Travel(State.Selected);
        else if (Tap(EKeys::SpaceBar))
        {
            State.MapOpen=false;
            State.TourIndex=-1;
            const auto& Pin=State.Pins[State.Selected];
            Target(Pin.At,Pin.Name);
            Notify(TEXT("Ціль обрано"));
        }
        return;
    }
    if (Tap(EKeys::I) || (State.RadioInfo && Tap(EKeys::Escape))) State.RadioInfo=!State.RadioInfo;
    if (Tap(EKeys::L) || Tap(EKeys::N))
    {
        Notify(Tap(EKeys::N)?Radio->Next():Radio->Toggle());
        RadioEnabled=Radio->IsPlaying();
        AudioPrefs(true);
    }
    if (Tap(EKeys::LeftBracket)||Tap(EKeys::RightBracket))
    {
        Notify(Radio->VolumeStep(Tap(EKeys::LeftBracket)?-1:1),1.f);
        AudioPrefs(true);
    }
    if (Tap(EKeys::O))
    {
        State.AmbientOn=!State.AmbientOn;
        CityAudio->SetEnabled(State.AmbientOn);
        AudioPrefs(true);
        Notify(State.AmbientOn?TEXT("Звуки міста увімкнено"):TEXT("Звуки міста вимкнено"));
    }
    AudioStatus();
    if (State.RadioInfo) return;
    if (Tap(EKeys::T)) Daylight(!Golden);
    if (Tap(EKeys::B)) { Studio(!State.Studio); return; }
    // On foot the left button punches or fires (Combat.cpp).
    if (!State.Studio && (Tap(EKeys::K) || (Tap(EKeys::LeftMouseButton) && Active>=0)))
        SceneEffect(Tap(EKeys::K));
    if (State.Studio)
    {
        if (Tap(EKeys::K) || Tap(EKeys::LeftMouseButton)) Collapse();
        if (Tap(EKeys::R)) { Studio(true); return; }
        if (Tap(EKeys::M)||Tap(EKeys::G)||Tap(EKeys::J)) { Notify(TEXT("B — повернутися до міста")); return; }
    }
    if (Tap(EKeys::M)) { State.MapOpen=true; return; }
    if (Tap(EKeys::P)) { State.Settings=true; return; }
    if (Tap(EKeys::H)) State.Hidden=!State.Hidden;
    if (Tap(EKeys::R)) { ResetRide(); return; }
    const FKey Shortcuts[]={EKeys::One,EKeys::Two,EKeys::Three,EKeys::Four,EKeys::Five,EKeys::Six,EKeys::Seven};
    for (int32 I=0;I<7;++I)
        if (Tap(Shortcuts[I]) && State.Town.Shortcuts.IsValidIndex(I)) { Travel(State.Town.Shortcuts[I]); return; }
    if (Tap(EKeys::G))
    {
        if (State.TourIndex>=0)
        {
            State.TourIndex=-1;
            Target(FVector2D::ZeroVector,TEXT(""));
            Notify(TEXT("Коло вимкнено"));
        }
        else if (State.Town.Tour.IsEmpty()) Notify(TEXT("Кола в цьому місті ще немає"));
        else Travel(State.Town.TourPlace,true);
        return;
    }
    if (Tap(EKeys::J))
    {
        if (State.JobIndex>=0)
        {
            State.JobIndex=-1;
            State.Seconds=0;
            Target(FVector2D::ZeroVector,TEXT(""));
            Notify(TEXT("Доставку скасовано"));
        }
        else if (State.Town.Stops.IsEmpty()) Notify(TEXT("Доставки в цьому місті ще немає"));
        else if (!Sim.ride) Notify(TEXT("Сядь на скутер або в авто"));
        else
        {
            State.TourIndex=-1;
            State.JobIndex=0;
            State.Seconds=float(State.Town.StopSeconds[0]);
            const auto& First=State.Pins[State.Town.Stops[0]];
            Target(First.At,First.Name);
            Notify(State.Town.StopHint);
        }
    }
    if (Tap(EKeys::F)) ChangeSeat(false);
    else if (Tap(EKeys::E)) ChangeSeat(true);
    if (Tap(EKeys::C))
    {
        Sim.mode=Sim.inspecting()?0:(Sim.mode+1)%3;
        Sim.center();
        Notify(Sim.mode==0?TEXT("Камера за спиною"):Sim.mode==1?TEXT("Від першої особи"):TEXT("Вид згори"),1.2f);
    }
    if (Tap(EKeys::V)) Sim.rear=!Sim.rear;
    if (Tap(EKeys::X)||Tap(EKeys::MiddleMouseButton)) Sim.center();
    if (Tap(EKeys::MouseScrollUp)) Sim.wheel(1);
    if (Tap(EKeys::MouseScrollDown)) Sim.wheel(-1);
    float DX=0,DY=0;
    PC->GetInputMouseDelta(DX,DY);
    Sim.look(DX,-DY);
}

void ADniproPawn::UpdateTask(double Dt)
{
    auto& S=State;
    const FVector2D Here(S.Sim.x,S.Sim.y);
    if (S.TourIndex>=0)
    {
        const auto& Tour=S.Town.Tour;
        if (FVector2D::Distance(Here,Tour[S.TourIndex].At)<Tour[S.TourIndex].Radius && ++S.TourIndex==Tour.Num())
        {
            S.TourIndex=-1;
            Target(FVector2D::ZeroVector,TEXT(""));
            Notify(S.Town.TourDone,4);
            return;
        }
        const auto& Point=Tour[S.TourIndex];
        if (!S.HasTarget || S.Target!=Point.At) Target(Point.At,Point.Hint);
    }
    if (S.JobIndex>=0)
    {
        S.Seconds-=float(Dt);
        if (S.Seconds<=0)
        {
            S.Seconds=0;
            S.JobIndex=-1;
            Target(FVector2D::ZeroVector,TEXT(""));
            Notify(TEXT("Час вийшов. J — спробувати ще"));
        }
        else if (S.Sim.ride && FVector2D::Distance(S.Target,Here)<S.Pins[S.Town.Stops[S.JobIndex]].Radius)
        {
            if (++S.JobIndex==S.Town.Stops.Num())
            {
                S.Cash+=500;
                S.JobIndex=-1;
                S.Seconds=0;
                Target(FVector2D::ZeroVector,TEXT(""));
                Notify(TEXT("Доставка завершена • +500 ₴"),4);
            }
            else
            {
                const auto& Next=S.Pins[S.Town.Stops[S.JobIndex]];
                const double Extra=S.Town.StopSeconds[S.JobIndex];
                Target(Next.At,Next.Name);
                S.Seconds+=float(Extra);
                Notify(FString::Printf(TEXT("Наступна точка • +%d с"),FMath::RoundToInt(Extra)));
            }
        }
    }
    else if (S.TourIndex<0 && S.HasTarget && FVector2D::Distance(S.Target,Here)<5.)
    {
        Target(FVector2D::ZeroVector,TEXT(""));
        Notify(TEXT("Ти на місці"));
    }
    NavTime-=float(Dt);
    if (S.HasTarget && NavTime<=0)
    {
        NavTime=.28f;
        S.Route=GPS.Route(Here,S.Target);
    }
}

void ADniproPawn::Tick(float DeltaSeconds)
{
    Super::Tick(DeltaSeconds);
    if (!Ready) return;
    auto* PC=Cast<APlayerController>(GetController());
    if (!PC) return;
    if (DemoTick>=0) { DemoFrame(); return; }
    if (BreakFrame>=0) { ValidateSet(); return; }
    if (Survey>=0) { SurveyFrame(); return; }
    if (ShotIndex>=0) { ShotFrame(); return; }
    if (FilmTick>=0) { FilmFrame(); return; }
    if (TestTick>=0) ValidateControls(PC);
    if (FightTick>=0) ValidateFight(PC);
    if (TownTick>=0) ValidateTowns(PC);
    Operate(PC);
    if (State.Settings||State.MapOpen||State.RadioInfo) return;
    const double Dt=FMath::Min(.12,double(DeltaSeconds));
    Combat(PC,Dt);
    Elapsed+=Dt;
    for (auto& Bus:Traffic) Bus.Update(Elapsed);
    auto Down=[PC](const FKey& A,const FKey& B){return PC->IsInputKeyDown(A)||PC->IsInputKeyDown(B);};
    // Space brakes a vehicle and jumps on foot.
    const bool Space=PC->IsInputKeyDown(EKeys::SpaceBar);
    const bool JumpTap=Active<0 && Space && !JumpHeld;
    JumpHeld=Space;
    Dnipro::Input Keys{
        double(Down(EKeys::W,EKeys::Up))-double(Down(EKeys::S,EKeys::Down)),
        double(Down(EKeys::D,EKeys::Right))-double(Down(EKeys::A,EKeys::Left)),
        Space && Active>=0,Down(EKeys::LeftShift,EKeys::RightShift)
    };
    // After a hard landing he lies a moment and gets up before walking on.
    if (Stagger>0. && Active<0)
    {
        Stagger=FMath::Max(0.,Stagger-Dt);
        Keys.throttle=Keys.turn=0;
        Keys.sprint=false;
    }
    Hop(Dt,JumpTap && Stagger<=0.);
    DriveGame(Dt,Keys);
    Sync(false,Dt);
    if (!State.Studio) UpdateTask(Dt);
    NoticeTime-=float(Dt);
    if (NoticeTime<=0) State.Notice.Reset();
}

// Reference shots: each line of the -DniproShots file is
// name x y height azimuth pitch fov, in local metres and degrees.
void ADniproPawn::ShotFrame()
{
    if (FScreenshotRequest::IsScreenshotRequested()) return;
    while (ShotIndex<Shots.Num() && Shots[ShotIndex].TrimStartAndEnd().IsEmpty()) ++ShotIndex;
    if (ShotIndex>=Shots.Num())
    {
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOTS_OK"));
        FPlatformMisc::RequestExit(false);
        return;
    }
    TArray<FString> F;
    Shots[ShotIndex].ParseIntoArrayWS(F);
    // Stills must not catch textures half streamed in.
    if (ShotFrames==34) IStreamingManager::Get().StreamAllResources(4.f);
    if (F[0]==TEXT("day") || F[0]==TEXT("evening"))
    {
        // The light for the pictures that follow.
        Daylight(F[0]==TEXT("evening"));
        ++ShotIndex;
        return;
    }
    if (F.Num()>=2 && F[0]==TEXT("exec"))
    {
        // exec COMMAND: a console command before the next picture.
        GEngine->Exec(GetWorld(),*Shots[ShotIndex].TrimStartAndEnd().RightChop(5));
        ++ShotIndex;
        return;
    }
    if (F.Num()==3 && F[1]==TEXT("site") && City)
    {
        // name site N: look at the drinkers by the N-th nearest container site
        // without a fire, from 3.6 m, to judge the people up close.
        const auto& Sites=City->DumpSites();
        const FVector2D Start(DniproSpace::Location(Homes[0].Position.X,Homes[0].Position.Y));
        TArray<int32> Order;
        for (int32 I=0;I<Sites.Num();++I) if (!Sites[I].Fire) Order.Add(I);
        Order.Sort([&](int32 A,int32 B){ return FVector2D::DistSquared(Sites[A].At,Start)<FVector2D::DistSquared(Sites[B].At,Start); });
        const int32 N=FMath::Clamp(FCString::Atoi(*F[2]),0,Order.Num()-1);
        if (Order.IsValidIndex(N))
        {
            const auto& Site=Sites[Order[N]];
            const FVector2D Dir(std::cos(Site.Yaw),std::sin(Site.Yaw)),Side(-Dir.Y,Dir.X);
            const FVector2D From=Site.At-Dir*120.-Side*620.,Look=Site.At-Side*150.-From;
            Shots[ShotIndex]=FString::Printf(TEXT("%s %.2f %.2f 2.1 %.2f -16 52"),*F[0],From.Y/100.+1120.,From.X/100.+1120.,
                FMath::RadiansToDegrees(std::atan2(Look.Y,Look.X)));
        }
        else ++ShotIndex;
        return;
    }
    if (F.Num()==8 && F[1]==TEXT("car"))
    {
        // name car N angle distance height pitch fov: circle fleet car N (0-based).
        const int32 N=FCString::Atoi(*F[2])+1;
        if (Vehicles.IsValidIndex(N))
        {
            const auto& V=Vehicles[N];
            const double A=V.Heading+FMath::DegreesToRadians(FCString::Atod(*F[3])),D=FCString::Atod(*F[4]);
            const FVector2D From=V.Position+FVector2D(std::sin(A),std::cos(A))*D,Look=V.Position-From;
            Shots[ShotIndex]=FString::Printf(TEXT("%s %.2f %.2f %s %.2f %s %s"),*F[0],From.X,From.Y,*F[5],
                FMath::RadiansToDegrees(std::atan2(Look.X,Look.Y)),*F[6],*F[7]);
        }
        else ++ShotIndex;
        return;
    }
    if (F.Num()==8 && F[1]==TEXT("transit"))
    {
        // name transit N angle distance height pitch fov: circle the N-th bus
        // or tram (traffic stands still in shot mode); angle 0 is dead ahead.
        const int32 N=FCString::Atoi(*F[2]);
        if (Traffic.IsValidIndex(N))
        {
            const auto& V=Traffic[N].Vehicle;
            const double A=V.Heading+FMath::DegreesToRadians(FCString::Atod(*F[3])),D=FCString::Atod(*F[4]);
            const FVector2D From=V.Position+FVector2D(std::sin(A),std::cos(A))*D,Look=V.Position-From;
            Shots[ShotIndex]=FString::Printf(TEXT("%s %.2f %.2f %s %.2f %s %s"),*F[0],From.X,From.Y,*F[5],
                FMath::RadiansToDegrees(std::atan2(Look.X,Look.Y)),*F[6],*F[7]);
        }
        else ++ShotIndex;
        return;
    }
    if (F.Num()==8 && F[1]==TEXT("hero"))
    {
        // name hero POSE angle distance height pitch fov: the hero near the
        // start, standing, walking, running, mid-jump, falling, landing, on
        // the scooter, getting on it (mount) or at the wheel of the first fleet car. Angle 0 is in
        // front of him; he stays on the spot so the framing holds. On wheels
        // the pose may name a manoeuvre after a dot (scooter.turn, car3.drift,
        // car.brake, scooter.go, car.jolt), driven for the last second before
        // the picture; distance 0 keeps the game's own camera.
        FString Pose=F[2],Trick;
        F[2].Split(TEXT("."),&Pose,&Trick);
        auto& Sim=State.Sim;
        if (ShotFrames==0)
        {
            State.Hidden=true;
            Stagger=0;
            if (Pose==TEXT("scooter")) Ride(0);
            else if (Pose.StartsWith(TEXT("car"))) Ride(Pose.Len()>3?FCString::Atoi(*Pose+3)+1:1);
            else if (Pose==TEXT("wreck")) { Ride(1); Vehicles[Active].Damage=.95; }
            else
            {
                Active=-1;
                Sim.ride=Sim.car=false;
                Sim.reset(1849.,317.,FMath::DegreesToRadians(106.3));
                if (Pose==TEXT("mount")) Sim.reset(Vehicles[0].Position.X+.9,Vehicles[0].Position.Y,FMath::DegreesToRadians(-90.));
                Sync(true,0);
            }
        }
        if (Pose==TEXT("mount") && ShotFrames==36) ChangeSeat(false);
        const double Frame=.033;
        Elapsed+=Frame;
        // aim: the Makarov raised (aimleft/aimright/aimback: stepping that
        // way with it); punch: a cross at full stretch.
        const bool Firing=Pose.StartsWith(TEXT("fire"));
        const bool Aims=Pose.StartsWith(TEXT("aim")) || Firing;
        State.Weapon=Aims || Pose==TEXT("hip")?1:0;
        State.Aiming=Aims;
        Sim.strafe=Aims;
        AimAhead=true;
        HeroMove=1;
        Swing=Pose==TEXT("punch") && ShotFrames>=36?(ShotFrames-36)*.033:-1.;
        if (Active<0)
        {
            // walk, jog, run (sprint); start: setting off at frame 25; stop,
            // sprintstop: letting go of the keys at frame 30; turn: turning on
            // the spot from frame 25. He stays put so the framing holds.
            const double T=(ShotFrames-30)*Frame;
            double Pace=Pose==TEXT("walk")?1.72:Pose==TEXT("jog")?3.4:Pose==TEXT("run")?6.1:0.,Way=0.,Wish=Pace;
            if (Pose==TEXT("aimleft") || Pose==TEXT("aimright") || Pose==TEXT("aimback"))
            {
                Pace=Wish=1.72;
                Way=Pose==TEXT("aimleft")?-UE_HALF_PI:Pose==TEXT("aimright")?UE_HALF_PI:UE_PI;
            }
            if (Pose==TEXT("start")) { const double S=(ShotFrames-25)*Frame; Wish=S>0.?1.72:0.; Pace=S>0.?1.72*(1.-std::exp(-8.*S)):0.; }
            if (Pose==TEXT("stop") || Pose==TEXT("sprintstop"))
            {
                const double Top=Pose==TEXT("stop")?1.72:6.1;
                Pace=T<0.?Top:Top*std::exp(-Dnipro::DriveSim::footBrake*T);
                Wish=T<0.?Top:0.;
            }
            if (Pose==TEXT("turn") && ShotFrames>=25) Sim.yaw=FMath::UnwindRadians(Sim.yaw+2.6*Frame);
            // fire: one shot from the raised pistol two frames before the picture.
            // fxtestN: every Niagara effect laid out in front of him, the
            // picture N frames after the second burst (frame 20 compiles them).
            if (Pose.StartsWith(TEXT("fxtest")) && (ShotFrames==20 || ShotFrames==40))
            {
                const FVector2D Fw(std::sin(Sim.yaw),std::cos(Sim.yaw)),Rt(Fw.Y,-Fw.X);
                auto At=[&](double Ahead,double Side,double Up)
                {
                    const FVector2D P=FVector2D(Sim.x,Sim.y)+Fw*Ahead+Rt*Side;
                    return DniproSpace::Location(P.X,P.Y,FootZ+Up);
                };
                const FVector Back=FVector(-Fw.Y,-Fw.X,0.);
                Effects->Impact(At(3.,-1.2,0.),FVector::UpVector,FVector(Fw.Y,Fw.X,-.5),0,1.5f);
                Effects->Impact(At(3.,0.,0.),FVector::UpVector,FVector(Fw.Y,Fw.X,-.5),4,1.5f);
                Effects->Impact(At(3.,1.2,.8),Back,-Back,1,1.5f);
                Effects->Flicker(At(4.,-2.,1.),Back,1.f);
                Effects->Muzzle(At(2.2,.6,1.4),Back);
                Effects->Tracer(At(1.,1.6,1.4),At(25.,1.6,.6));
            }
            if (Pose.StartsWith(TEXT("fxtest")) && ShotFrames>=20)
            {
                const FVector2D P=FVector2D(Sim.x,Sim.y)+FVector2D(std::sin(Sim.yaw),std::cos(Sim.yaw))*6.;
                Effects->Keep(77,1,DniproSpace::Location(P.X,P.Y,FootZ),.6f);
                Effects->Keep(78,0,DniproSpace::Location(P.X,P.Y,FootZ+.6),.8f);
            }
            // (A first shot at frame 20 lets the editor compile the effects.)
            if (Firing && (ShotFrames==20 || ShotFrames==40)) { State.Rounds=FMath::Max(State.Rounds,1); HeroMove=2; Swing=0.; Fire(); }
            if (Firing && ShotFrames>40) { HeroMove=2; Swing=(ShotFrames-40)*Frame; }
            Sim.stage(Pace,Sim.yaw+Way,Wish);
            const bool Takeoff=(Pose==TEXT("jump") && ShotFrames==30)||(Pose==TEXT("land") && ShotFrames==20);
            if ((Pose==TEXT("fall")||Pose==TEXT("tumble")) && ShotFrames==28) { FootZ+=2.9; FootAir=true; FootVz=0; }
            Hop(Frame,Takeoff);
        }
        if (Active>=0 && !Trick.IsEmpty())
        {
            const int32 Left=45-ShotFrames;
            if (Left==44)
            {
                // The wide start of Danube Street, clear of walls.
                Sim.reset(1842.5,317.6,FMath::DegreesToRadians(-16.3));
                Sync(true,0);
            }
            if (Left==34) Sim.speed=Trick==TEXT("drift")?13.:Trick==TEXT("brake")?15.:Trick==TEXT("go")?0.:Active==0?9.:10.5;
            Dnipro::Input Keys;
            if (Left<34)
            {
                Keys.throttle=Trick==TEXT("brake")?(Left<13?-1.:0.):Trick==TEXT("drift")?0.:Trick==TEXT("go")?1.:.35;
                if (Trick==TEXT("turn") || Trick==TEXT("drift")) Keys.turn=Left<26?1.:0.;
                if (Trick==TEXT("left")) Keys.turn=Left<26?-1.:0.;
                Keys.stop=Trick==TEXT("drift") && Left<24;
            }
            Sim.grip=1.;
            Sim.step(Frame,Keys,[](double,double,double){ return true; });
        }
        Sync(false,Frame);
        const FVector2D Target=Active<0?FVector2D(Sim.x,Sim.y):Vehicles[Active].Position;
        const double Heading=Active<0?Sim.yaw:Vehicles[Active].Heading;
        const double A=Heading+FMath::DegreesToRadians(FCString::Atod(*F[3])),D=FCString::Atod(*F[4]);
        const FVector2D From=Target+FVector2D(std::sin(A),std::cos(A))*D,Look=Target-From;
        if (D>0.) CameraPose={From.X,From.Y,FCString::Atod(*F[5]),std::atan2(Look.X,Look.Y),
                    FMath::DegreesToRadians(FCString::Atod(*F[6])),FCString::Atod(*F[7]),false};
        // fireN: the picture N frames after the shot (default 2).
        const int32 Take=Firing?41+FMath::Max(1,Pose.Len()>4?FCString::Atoi(*Pose+4):1):
                         Pose.StartsWith(TEXT("fxtest"))?40+FMath::Max(1,Pose.Len()>6?FCString::Atoi(*Pose+6):1):Pose==TEXT("wreck")?75:Pose==TEXT("jump")?38:Pose==TEXT("fall")?36:Pose==TEXT("land")?41:Pose==TEXT("tumble")?66:45;
        if (++ShotFrames<Take) return;
        const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Shots"));
        IFileManager::Get().MakeDirectory(*Folder,true);
        FScreenshotRequest::RequestScreenshot(Folder/(F[0]+TEXT(".png")),false,false);
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT_HERO %s air=%d z=%.2f"),*F[0],FootAir?1:0,FootZ);
        if (Active>=0 && PlayerBody.Body)
        {
            // Where the seated body ended up in the vehicle's own frame (cm,
            // +X front, +Y right, +Z up from the road), to fit the seats.
            const auto& V=Vehicles[Active];
            const FVector Base=DniproSpace::Location(V.Position.X,V.Position.Y,V.Height);
            const FRotator Yaw(0.,FMath::RadiansToDegrees(V.Heading),0.);
            for (const TCHAR* Bone:{TEXT("pelvis"),TEXT("head"),TEXT("foot_l"),TEXT("hand_l")})
            {
                const FVector W=PlayerBody.Body->GetBoneLocation(FName(Bone));
                const FVector L=Yaw.UnrotateVector(W-Base);
                UE_LOG(LogTemp,Display,TEXT("DNIPRO_SEAT %s %s x=%.1f y=%.1f z=%.1f"),*F[0],Bone,L.X,L.Y,L.Z);
            }
        }
        ShotFrames=0;
        ++ShotIndex;
        return;
    }
    if ((F.Num()==8 || F.Num()==9) && F[1]==TEXT("person"))
    {
        // name person K angle distance height pitch fov [kill|hit|scare]:
        // follow the K-th nearest passer-by from the start, camera circling
        // with them; optionally shoot them dead, strike them, or fire nearby.
        if (ShotFrames==0)
        {
            State.Hidden=true;
            State.Sim.reset(Homes[0].Position.X,Homes[0].Position.Y,0.);
            Sync(true,0);
            const FVector2D Here(State.Sim.x,State.Sim.y);
            TArray<int32> Order;
            for (int32 I=0;I<Neighbours.Num();++I) if (Neighbours[I].Active && !Neighbours[I].Species) Order.Add(I);
            Order.Sort([&](int32 A,int32 B){ return (Neighbours[A].At-Here).SizeSquared()<(Neighbours[B].At-Here).SizeSquared(); });
            const int32 K=FCString::Atoi(*F[2]);
            if (!Order.IsValidIndex(K)) { ++ShotIndex; return; }
            ShotTarget=Order[K];
            const auto* Who=Neighbours[ShotTarget].Avatar;
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT_PERSON %s %s"),*F[0],Who?*Who->GetClass()->GetName():TEXT("jointed"));
        }
        const auto& N=Neighbours[ShotTarget];
        const double A=N.Heading+FMath::DegreesToRadians(FCString::Atod(*F[3])),D=FCString::Atod(*F[4]);
        const FVector2D From=N.At+FVector2D(std::sin(A),std::cos(A))*D,Look=N.At-From;
        const double Frame=FMath::Min(.05,double(GetWorld()->GetDeltaSeconds()));
        Elapsed+=Frame;
        Sync(false,Frame);
        CameraPose={From.X,From.Y,FCString::Atod(*F[5]),std::atan2(Look.X,Look.Y),
                    FMath::DegreesToRadians(FCString::Atod(*F[6])),FCString::Atod(*F[7]),true};
        if (F.Num()==9 && ShotFrames==10)
        {
            auto& Who=Neighbours[ShotTarget];
            const FVector Chest=DniproSpace::Location(Who.At.X,Who.At.Y,1.3);
            const FVector Push=FVector(Look.Y,Look.X,0.).GetSafeNormal()*320.+FVector(0,0,60);
            if (F[8]==TEXT("kill")) Damage(Who,300.,Chest,Push,false,true);
            else if (F[8]==TEXT("hit")) Damage(Who,18.,Chest,Push,false,false);
            else Alarm(Who.At,30.,1);
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_SHOT_FIGHT %s %s dead=%d mood=%d"),*F[0],*F[8],Who.Dead?1:0,Who.Mood);
        }
        if (++ShotFrames<45) return;
        const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Shots"));
        IFileManager::Get().MakeDirectory(*Folder,true);
        FScreenshotRequest::RequestScreenshot(Folder/(F[0]+TEXT(".png")),false,false);
        ShotFrames=0;
        ++ShotIndex;
        return;
    }
    if (F.Num()<7) { ++ShotIndex; return; }
    const double X=FCString::Atod(*F[1]),Y=FCString::Atod(*F[2]),Z=FCString::Atod(*F[3]);
    const double Yaw=FMath::DegreesToRadians(FCString::Atod(*F[4])),Pitch=FMath::DegreesToRadians(FCString::Atod(*F[5]));
    if (ShotFrames==0)
    {
        if (FParse::Param(FCommandLine::Get(),TEXT("DniproEvening"))) Daylight(false);
        State.Hidden=true;
        // Park the rider well behind the camera, out of frame.
        State.Sim.reset(X-14.*std::sin(Yaw),Y-14.*std::cos(Yaw),Yaw);
        Sync(true,0);
    }
    const double Frame=FMath::Min(.05,double(GetWorld()->GetDeltaSeconds()));
    Elapsed+=Frame;
    Sync(false,Frame);
    CameraPose={X,Y,Z,Yaw,Pitch,FCString::Atod(*F[6]),true};
    ++ShotFrames;
    const bool Building=(GDistanceFieldAsyncQueue && GDistanceFieldAsyncQueue->GetNumOutstandingTasks()>0) ||
        (GCardRepresentationAsyncQueue && GCardRepresentationAsyncQueue->GetNumOutstandingTasks()>0);
    // New scanned assets compile their shaders on first sight in the editor.
    if (Building || (GShaderCompilingManager && GShaderCompilingManager->IsCompiling())) ShotFrames=FMath::Min(ShotFrames,12);
    if (ShotFrames<45) return;
    const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Shots"));
    IFileManager::Get().MakeDirectory(*Folder,true);
    FScreenshotRequest::RequestScreenshot(Folder/(F[0]+TEXT(".png")),false,false);
    ShotFrames=0;
    ++ShotIndex;
}

// Deterministic offscreen acceptance pass, enabled only via -DniproSurvey.
void ADniproPawn::SurveyFrame()
{
    if (FScreenshotRequest::IsScreenshotRequested()) return;
    // The first city has its own list. Elsewhere: the start, the first places,
    // the map, the pause screen, a car, the ride and the container sites.
    static const TArray<int32> Views=[&]() -> TArray<int32> {
        if (DniproSpace::Town().IsEmpty())
            return {0,37,17,41,35,34,43,44,45,20,19,-1,-2,-3,-4,-5,-6,-7,-8,-9,-10,-11,-12,-13,-14,46,47,48,50,51,52};
        TArray<int32> List={0};
        for (int32 I=1;I<=FMath::Min(12,State.Pins.Num());++I) List.Add(I);
        List.Append({-1,-3,-8,-13,-14});
        return List;
    }();
    if (Survey>=Views.Num())
    {
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_SURVEY_OK"));
        FPlatformMisc::RequestExit(false);
        return;
    }
    const int32 Pin=Views[Survey];
    static double ViewStart=0.;
    if (SurveyFrames==0)
    {
        ViewStart=FPlatformTime::Seconds();
        State.RadioInfo=Pin==-12;
        State.MapOpen=Pin==-1;
        State.Settings=Pin==-2;
        State.Hidden=Pin>0;
        if (Pin>0) Travel(Pin-1);
        if (Pin==-3) { ResetRide(); ChangeSeat(true); }
        if (Pin==-4) Studio(true);
        if (Pin==-5) { State.Hidden=true; Collapse(); }
        if (Pin==-6) State.Hidden=true;
        if (Pin==-7) { Studio(false); Travel(42); State.Sim.center(); State.Hidden=true; }
        if (Pin==-8) { ResetRide(); State.Hidden=true; }
        if (Pin==-9) { ResetRide(); Daylight(true); State.Hidden=true; }
        if (Pin==-10) { Travel(36); State.Hidden=true; }
        if (Pin==-11) { Travel(42); State.Hidden=true; }
        if (Pin==-13 || Pin==-14)
        {
            // The container site nearest the start, with (-13) or without a
            // fire, seen from 13 m along the block.
            Daylight(false);
            const auto& Sites=City->DumpSites();
            const FVector Start=DniproSpace::Location(Homes[0].Position.X,Homes[0].Position.Y);
            int32 Best=INDEX_NONE;
            for (int32 I=0;I<Sites.Num();++I)
                if (Sites[I].Fire==(Pin==-13) && (Best==INDEX_NONE ||
                    FVector2D::DistSquared(Sites[I].At,FVector2D(Start))<FVector2D::DistSquared(Sites[Best].At,FVector2D(Start))))
                    Best=I;
            if (Best!=INDEX_NONE)
            {
                const auto& Site=Sites[Best];
                const FVector2D Dir(std::cos(Site.Yaw),std::sin(Site.Yaw)),Side(-Dir.Y,Dir.X);
                const FVector2D From=Site.At-Dir*680.+Side*360.;
                const FVector2D Look=Site.At-From;
                State.Hidden=true;
                State.Sim.reset(From.Y/100.+1120.,From.X/100.+1120.,std::atan2(Look.Y,Look.X));
                Sync(true,0);
            }
        }
        State.Notice.Reset();
        UE_LOG(LogTemp,Display,TEXT("View %d player %.2f,%.2f"),Pin,State.Sim.x,State.Sim.y);
    }
    const double Frame=FMath::Min(.05,double(GetWorld()->GetDeltaSeconds()));
    Elapsed+=Frame;
    if (Pin==-7 || Pin==-8)
    {
        auto& Sim=State.Sim;
        Sim.speed=Pin==-7?10.:7.;
        Sim.step(Frame,{1.,0.,false,false},[this](double X,double Y,double H) {
            return !Busy(X,Y,.59,0);
        });
    }
    if (!State.MapOpen&&!State.Settings) Sync(false,Frame);
    ++SurveyFrames;
    // Uncooked runs build the distance fields and Lumen cards of newly streamed
    // blocks on the fly. Hold the shot until they are in and Lumen has settled.
    static int32 Waited=0;
    const bool Building=(GDistanceFieldAsyncQueue && GDistanceFieldAsyncQueue->GetNumOutstandingTasks()>0) ||
        (GCardRepresentationAsyncQueue && GCardRepresentationAsyncQueue->GetNumOutstandingTasks()>0);
    // -DniproSettle=N also holds each view for N real seconds, long enough for
    // a first uncooked run to fill the derived data cache.
    static const double Settle=[]{ double N=0.; FParse::Value(FCommandLine::Get(),TEXT("DniproSettle="),N); return N; }();
    if ((Building && Waited<3600) || FPlatformTime::Seconds()-ViewStart<Settle)
    {
        ++Waited;
        SurveyFrames=FMath::Min(SurveyFrames,12);
        return;
    }
    if (Pin==-5 ? Frontages.FindByPredicate([](const FFrontage& B){return B.Age>=0 && B.Age<.34;})!=nullptr :
        Pin==-6 ? Frontages.FindByPredicate([](const FFrontage& B){return B.Age>=0 && B.Age<1.89;})!=nullptr :
        SurveyFrames<(Pin==0?100:Pin==-7||Pin==-8?116:Pin<=-9?86:42)) return;
    const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Survey"));
    IFileManager::Get().MakeDirectory(*Folder,true);
    const auto Path=Folder/FString::Printf(TEXT("view_%d.png"),Pin);
    FScreenshotRequest::RequestScreenshot(Path,false,false);
    SurveyFrames=0;
    ++Survey;
}
