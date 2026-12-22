#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/PlayerController.h"
#include "InputCoreTypes.h"
#include "InputKeyEventArgs.h"
#include "UnrealClient.h"
#include "HAL/FileManager.h"
#include "Engine/World.h"
#include "ProceduralMeshComponent.h"
#include "AudioDevice.h"
#include "AudioMixerDevice.h"
#include "AudioMixerPlatformNonRealtime.h"
#include "Misc/FileHelper.h"
#include "StreetRadio.h"

// Send paired key events to this game's local controller only. The test uses
// the real Tick/Operate path, including menu gating and camera updates.
void ADniproPawn::ValidateControls(APlayerController* PC)
{
    const FKey Sequence[]={EKeys::F,EKeys::F,EKeys::C,EKeys::C,EKeys::C,EKeys::E,EKeys::R,
        EKeys::M,EKeys::Down,EKeys::M,EKeys::J,EKeys::J,EKeys::G,EKeys::G,EKeys::Five,
        EKeys::T,EKeys::B,EKeys::K,EKeys::R,EKeys::B,EKeys::R,EKeys::I,EKeys::O,EKeys::O,EKeys::LeftBracket,EKeys::RightBracket,
        EKeys::N,EKeys::N,EKeys::N,EKeys::N,EKeys::L,EKeys::L,EKeys::I,
        EKeys::One,EKeys::LeftMouseButton,EKeys::K,EKeys::R,EKeys::W};
    const int32 Tick=TestTick++-10;
    if (Tick<0) return;
    const int32 Step=FMath::Min(Tick/6,int32(UE_ARRAY_COUNT(Sequence))-1);
    const int32 Frame=Tick-Step*6;
    const FKey Key=Sequence[Step];
    const bool FinalStep=Step==UE_ARRAY_COUNT(Sequence)-1;
    if (Frame==0 || Frame==(FinalStep?100:3))
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),Key,
            Frame==0?IE_Pressed:IE_Released,Frame==0?1.f:0.f,false,FPlatformTime::Cycles64()));
    }
    if (Frame!=(FinalStep?102:4)) return;
    const bool Checks[]={
        Active<0, Active==0, State.Sim.mode==1, State.Sim.mode==2, State.Sim.mode==0,
        Active>0,Active==0,State.MapOpen,State.Selected==4,!State.MapOpen,State.JobIndex==0,
        State.JobIndex<0,State.TourIndex>=0,State.TourIndex<0,State.Selected==42 && State.Sim.inspecting(),
        Golden,State.Studio && Frontages.Num()==8,State.Collapsed==1,
        State.Studio && State.Collapsed==0,!State.Studio && State.Sim.inspecting(),
        State.Selected==3 && Active==0,State.RadioInfo,!State.AmbientOn,State.AmbientOn,
        State.RadioLevel==25,State.RadioLevel==30,
        State.TrackName.Contains(TEXT("Kwame")),State.TrackName.Contains(TEXT("Alexandr")),
        State.TrackName.Contains(TEXT("Terror Zone")),State.TrackName.Contains(TEXT("Scott Altham")),
        !State.RadioPlaying,State.RadioPlaying,!State.RadioInfo,
        State.Selected==36,State.WallMarks>0,InspectDamage(200.,24),!State.WallMarks,
        State.Sim.speed>.1 && State.Sim.y>316.01
    };
    static_assert(UE_ARRAY_COUNT(Checks)==UE_ARRAY_COUNT(Sequence));
    if (!Checks[Step])
    {
        UE_LOG(LogTemp,Error,TEXT("DNIPRO_INPUT_FAIL step=%d key=%s"),Step,*Key.ToString());
        FPlatformMisc::RequestExitWithStatus(false,1);
    }
    else if (FinalStep)
    {
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_INPUT_OK checks=%d speed=%.2f"),int32(UE_ARRAY_COUNT(Sequence)),State.Sim.speed);
        FPlatformMisc::RequestExit(false);
    }
}

// Only the opt-in development showcase renders the game's stereo mix offline.
// A frame advances it exactly 1/30 s regardless of PNG write time. No other
// application, microphone or system audio is used.
void ADniproPawn::RenderSound(bool Finish)
{
    auto* Device=GetWorld()->GetAudioDeviceRaw();
    if (!Device || !Device->IsNonRealtime()) return;
    auto* Mixer=static_cast<Audio::FMixerDevice*>(Device);
    auto* Backend=Mixer->GetAudioMixerPlatform();
    if (!Backend || Backend->GetPlatformApi()!=TEXT("NonRealtime")) return;
    if (!Finish)
    {
        if (FilmTick==30 || DemoTick==30) Device->StartRecording(nullptr,32.f);
        static_cast<Audio::FMixerPlatformNonRealtime*>(Backend)->RenderAudio(1./30.);
        return;
    }
    float Channels=0,Rate=0;
    const auto& PCM=Device->StopRecording(nullptr,Channels,Rate);
    if (!PCM.IsEmpty())
    {
        const auto Path=FPaths::ProjectSavedDir()/(DemoTick>=0?TEXT("Reel/mix.f32"):TEXT("Film/mix.f32"));
        FFileHelper::SaveArrayToFile(TArrayView<const uint8>(reinterpret_cast<const uint8*>(PCM.GetData()),
            int32(PCM.Num()*sizeof(float))),*Path);
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_AUDIO samples=%d rate=%.0f channels=%.0f"),PCM.Num(),Rate,Channels);
}

void ADniproPawn::ValidateSet()
{
    if (FScreenshotRequest::IsScreenshotRequested()) return;
    if (!BreakFrame && !TestShop) Studio(true);
    if (TestShop>=Frontages.Num())
    {
        const int32 Count=State.Collapsed;
        Studio(true);
        for (const auto& Shop:Frontages) for (const auto& Part:Shop.Pieces)
            if (Part.Mesh->IsSimulatingPhysics()||Part.Mesh->IsVisible()||!Shop.Whole->IsVisible())
            { UE_LOG(LogTemp,Error,TEXT("DNIPRO_RESET_FAIL")); FPlatformMisc::RequestExitWithStatus(false,1); return; }
        if (Count!=8) { UE_LOG(LogTemp,Error,TEXT("DNIPRO_COUNT_FAIL")); FPlatformMisc::RequestExitWithStatus(false,1); return; }
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_BREAK_OK shops=%d reset verified"),Count);
        FPlatformMisc::RequestExit(false);
        return;
    }
    auto& Shop=Frontages[TestShop];
    auto& Sim=State.Sim;
    const double North=Shop.Center.Y>1696.?1.:-1.;
    if (!BreakFrame)
    {
        State.Hidden=true;
        Sim.reset(Shop.Center.X-4.2,1696.-North*2.,North>0?.34:PI-.34);
        Sync(true,0);
    }
    if (BreakFrame==18) Collapse();
    Sync(false,1./30.);
    CameraPose={Shop.Center.X-5.9,1696.-North*3.7,2.45,North>0?.43:PI-.43,
                Shop.Height*.032-.139,52.,true};
    if ((TestShop==2 || TestShop==4) && (BreakFrame==16 || BreakFrame==29 || BreakFrame==45 || BreakFrame==58 || BreakFrame==73 || BreakFrame==111))
    {
        const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Survey"));
        IFileManager::Get().MakeDirectory(*Folder,true);
        const auto Path=Folder/FString::Printf(TEXT("view_%d.png"),(1+TestShop)*1000+BreakFrame);
        FScreenshotRequest::RequestScreenshot(Path,false,false);
    }
    if (++BreakFrame<120) return;
    int32 Count=0,Moved=0,Tilted=0,Under=0;
    for (const auto& Part:Shop.Pieces)
    {
        if (Part.Anchored) continue;
        const auto At=Part.Mesh->GetComponentLocation();
        ++Count;
        Moved+=int((At-Part.Pivot).Size2D()>35.);
        Tilted+=int(Part.Mesh->GetComponentQuat().GetAngle()>.5);
        Under+=int(At.Z<-5. || At.ContainsNaN());
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_MOTION shop=%d pieces=%d sideways=%d rotated=%d below=%d"),TestShop,Count,Moved,Tilted,Under);
    if (!Count || Under || Moved<Count*.4 || Tilted<Count*.35)
    {
        UE_LOG(LogTemp,Error,TEXT("DNIPRO_BREAK_FAIL shop=%d"),TestShop);
        FPlatformMisc::RequestExitWithStatus(false,1);
    }
    ++TestShop;
    BreakFrame=0;
}

void ADniproPawn::FilmFrame()
{
    if (FScreenshotRequest::IsScreenshotRequested()) return;
    constexpr int32 Length=138,Warmup=30;
    const int32 Shot=FilmTick/(Length+Warmup), Frame=FilmTick%(Length+Warmup);
    if (Shot>=6)
    {
        RenderSound(true);
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_FILM_OK frames=%d"),6*Length);
        FPlatformMisc::RequestExit(false);
        return;
    }
    constexpr double Dt=1./30.;
    const double T=FMath::Max(0.,(Frame-Warmup)/double(Length-1));
    if (Frame==0)
    {
        if (Shot==0) ResetRide();
        if (Shot==1) { Daylight(true); Travel(36); }
        if (Shot==2)
        {
            Travel(42);
            State.Sim.center();
            State.Sim.yaw=Dnipro::mapYaw(283.7);
            State.Sim.autoCenter=false;
            State.Sim.zoom=.82;
        }
        if (Shot==3) { State.Sim.zoom=1.; Daylight(false); Studio(true); }
        if (Shot==4) { Studio(true); State.Sim.reset(857.7,1694.,.34); Sync(true,0); }
        if (Shot==5) { Studio(false); Daylight(true); ResetRide(); }
        State.Hidden=Shot!=0;
        State.Notice.Reset();
    }
    Elapsed+=Dt;
    for (auto& Bus:Traffic) Bus.Update(Elapsed);
    auto& Sim=State.Sim;
    if (Shot==1) { Sim.orbit=State.Pins[36].Look-Sim.yaw-.28+.64*T; Sim.tilt=.035-.11*T; }
    if (Shot==2) { Sim.orbit=-1.07+.83*T; Sim.tilt=.155; }
    if (Shot==3) Sim.orbit=.48+.25*T;
    if ((Shot==3 || Shot==4) && Frame==Warmup+18) Collapse();
    if (Shot==5) { Sim.orbit=-.13+.18*T; Sim.tilt=.04; }
    if (Frame>=Warmup && (Shot==0 || Shot==2 || Shot==5))
    {
        if (Shot==2 && Frame==Warmup) Sim.speed=8.;
        const double Power=Shot==2?.23:1.;
        Sim.step(Dt,{Power,0.,false,false},[this](double X,double Y,double H){return !Busy(X,Y,.59,0);});
    }
    Sync(false,Dt);
    if (Shot==4) CameraPose={856.+1.9*T,1692.3,2.45+.45*T,.43-.128*T,.225-.19*T,52.,true};
    if (Frame>=Warmup)
    {
        const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Film"));
        if (!Shot && Frame==Warmup) IFileManager::Get().MakeDirectory(*Folder,true);
        const auto Path=Folder/FString::Printf(TEXT("shot_%04d.png"),Shot*Length+Frame-Warmup);
        FScreenshotRequest::RequestScreenshot(Path,false,false);
        RenderSound(false);
    }
    ++FilmTick;
}


// Scripted camera and repeatable gameplay regression, no input outside this process.
void ADniproPawn::DemoFrame()
{
    if (FScreenshotRequest::IsScreenshotRequested()) return;
    constexpr int32 Warm=30,Frames=120;
    const int32 Shot=DemoTick/(Warm+Frames),Index=DemoTick%(Warm+Frames),F=Index-Warm;
    const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Reel"));
    if (DemoTick==0) IFileManager::Get().MakeDirectory(*Folder,true);
    auto Check=[this](bool OK,const TCHAR* Name){
        if (!DemoTest) return;
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_EVAL %s %d"),Name,int32(OK));
        if (OK) ++DemoChecks;
    };
    if (Shot>=7)
    {
        if (DemoTest)
        {
            ResetRide();
            Check(!State.BrokenProps && !State.WallMarks && !State.Sim.damage && !Vehicles[16].Damage &&
                  !Vehicles[17].Damage && Vehicles[17].Position.Equals(Homes[17].Position,.001),TEXT("restored"));
            // Check that the locomotion component resumes ordinary activity
            // after a non-graphic contact animation in each character rig.
            for (int I:{0,1,3})
            {
                auto& N=Neighbours[I];
                N.Active=true; N.Recover=N.Stumble=0;
                N.At=FVector2D(State.Sim.x,State.Sim.y);
                State.Sim.speed=5.;
                UpdateLife(.033,false);
                const bool React=N.Stumble>0.;
                State.Sim.speed=0.;
                for (int J=0;J<108;++J) UpdateLife(.033,false);
                Check(React && N.Stumble<=0. && !N.Parts[0]->GetComponentLocation().ContainsNaN(),TEXT("recovery"));
            }
            if (DemoChecks!=12)
            {
                UE_LOG(LogTemp,Error,TEXT("DNIPRO_IMPACT_FAIL checks=%d"),DemoChecks);
                FPlatformMisc::RequestExitWithStatus(false,1); return;
            }
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_IMPACT_OK checks=%d"),DemoChecks);
        }
        else
        {
            RenderSound(true);
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_REEL_OK frames=%d"),7*Frames);
        }
        FPlatformMisc::RequestExit(false); return;
    }
    constexpr double Dt=1./30.;
    const double T=FMath::Max(F,0)*Dt;
    auto& S=State.Sim;
    if (Index==0)
    {
        if (State.Studio) Studio(false);
        ResetRide();
        if (Shot==1) Ride(16);
        if (Shot==2)
        {
            Ride(1);
            // Into the street props north of the covered row at No. 45.
            S.reset(1835.81,344.16,1.285);
            Sync(true,0);
        }
        if (Shot==3) Travel(36);
        if (Shot==4) Studio(true);
        if (Shot==5) { Daylight(true); Travel(42); S.center(); }
        if (Shot==6) { ChangeSeat(false); S.reset(1845.74,318.6,Dnipro::mapYaw(106.3)); }
        State.Hidden=true; State.Notice.Reset();
    }
    Elapsed+=Dt;
    for (auto& Bus:Traffic) Bus.Update(Elapsed);
    if (Shot==1 || Shot==2)
    {
        if (F==0) S.speed=Shot==1?17.:11.;
        if (F>=0) DriveGame(Dt,{0.,0.,Shot==2 && F>16,false});
    }
    if (Shot==3 && (F==12 || F==23 || F==40 || F==78)) SceneEffect(F>=40);
    if (Shot==4 && F==19) Collapse();
    if (Shot==5 && F>=0) DriveGame(Dt,{1.,0.,false,false});
    if (Shot==6 && F>=0) DriveGame(Dt,{1.,0.,false,F>34});
    Sync(false,Dt);
    if (Shot==0)
    {
        const double Yaw=Dnipro::mapYaw(106.3);
        const FVector2D Along(std::sin(Yaw),std::cos(Yaw)),Right(Along.Y,-Along.X);
        const auto Focus=FVector2D(1846.5,316.)+Along*(11.5-1.28*T);
        for (auto& N:Neighbours) for (auto* Part:N.Parts) Part->SetVisibility(false);
        FNeighbour::Frame(Neighbours[0],Focus-Right*1.19+Along*.58,Yaw+UE_PI,T*5.97,0.,Elapsed);
        FNeighbour::Frame(Neighbours[9],Focus,Yaw+UE_PI,T*6.03+.7,0.,Elapsed);
        FNeighbour::Frame(Neighbours[1],Focus+Right*.75-Along*.39,Yaw+UE_PI,T*11.05,0.,Elapsed);
        FNeighbour::Frame(Neighbours[5],Focus-Right*2.29+Along*(3.4-1.6*T),Yaw+UE_PI,T*7.55,1.,Elapsed);
        const auto Eye=Focus-Along*3.96+Right*(.91-.44*T);
        CameraPose={Eye.X,Eye.Y,1.25,Yaw-.33+.112*T,-.092,36.,false};
        if (F==24) Check(Neighbours[0].Parts.Num()>=13 && Neighbours[1].Parts.Num()>=11,TEXT("articulated"));
    }
    if (Shot==1)
    {
        CameraPose={1936.8+T*.57,599.7+T*.68,2.36,.13+T*.007,-.228,49.,false};
        for (auto& N:Neighbours) if ((N.At-FVector2D(1937.,604.)).Size()<12.)
            for (auto* Part:N.Parts) Part->SetVisibility(false);
        if (F==85)
        {
            Check(Vehicles[16].Damage>.2 && Vehicles[17].Damage>.1,TEXT("two cars"));
            Check((Vehicles[17].Position-Homes[17].Position).Size()>.5,TEXT("deflection"));
        }
    }
    if (Shot==2)
    {
        CameraPose={1838.99+T*.33,340.38,1.33,.41+T*.197,-.097,47.,false};
        if (F==70) Check(State.BrokenProps>=1,TEXT("street props"));
    }
    if (Shot==3)
    {
        if (F==28) Check(InspectDamage(24.,4),TEXT("local facade"));
        if (F==94) Check(InspectDamage(210.,30),TEXT("large effect"));
    }
    if (Shot==4)
    {
        S.orbit=.48+.055*T;
        if (F==78) Check(State.Collapsed==1,TEXT("studio"));
    }
    if (Shot==6 && F==68) Check(PlayerBody.Active && S.speed>4.,TEXT("running"));
    if (F>=0 && (!DemoTest || F==9 || F==26 || F==52 || F==95 || F==116))
    {
        FScreenshotRequest::RequestScreenshot(Folder/FString::Printf(TEXT("shot_%04d.png"),Shot*Frames+F),false,false);
        if (!DemoTest) RenderSound(false);
    }
    ++DemoTick;
}

// The fight through the real input path: a punch lands, Q takes the
// Makarov, shots kill, the body is a ragdoll on the ground, others run.
void ADniproPawn::ValidateFight(APlayerController* PC)
{
    const int32 T=FightTick++;
    auto Key=[&](const FKey& K,bool Down)
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),K,
            Down?IE_Pressed:IE_Released,Down?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    auto Fail=[&](const TCHAR* Why)
    {
        UE_LOG(LogTemp,Error,TEXT("DNIPRO_FIGHT_FAIL %s tick=%d"),Why,T);
        FPlatformMisc::RequestExitWithStatus(false,1);
        FightTick=-1;
    };
    auto& Sim=State.Sim;
    // Stand someone in front of him, at a given distance, and keep them there.
    auto Place=[&](double Gap)
    {
        auto& N=Neighbours[FightVictim];
        N.At=FVector2D(Sim.x,Sim.y)+FVector2D(std::sin(Sim.yaw),std::cos(Sim.yaw))*Gap;
        N.From=N.To=N.At;
        N.Rest=30.;
        N.Mood=0;
        N.Flee=N.Stumble=0.;
    };
    if (T==0)
    {
        State.Hidden=true;
        Active=-1;
        Sim.ride=Sim.car=false;
        Sim.reset(1846.5,316.,0.);
        Sync(true,0);
        return;
    }
    if (T==20)
    {
        double Best=1e9;
        for (int32 I=0;I<Neighbours.Num();++I)
        {
            const auto& N=Neighbours[I];
            const double D=(N.At-FVector2D(Sim.x,Sim.y)).SizeSquared();
            if (N.Active && !N.Species && N.Avatar && D<Best) { Best=D; FightVictim=I; }
        }
        if (FightVictim<0) return Fail(TEXT("nobody"));
    }
    if (FightVictim<0) return;
    auto& Victim=Neighbours[FightVictim];
    if (T>=20 && T<30) Place(.95);
    if (T==30) Key(EKeys::LeftMouseButton,true);
    if (T==33) Key(EKeys::LeftMouseButton,false);
    if (T==50) { if (Victim.Health<100.) ++FightPasses; else return Fail(TEXT("punch")); }
    if (T==52) Key(EKeys::Q,true);
    if (T==54) Key(EKeys::Q,false);
    if (T==58) { if (State.Weapon==1) ++FightPasses; else return Fail(TEXT("weapon")); }
    if (T>=58 && T<130 && !Victim.Dead) Place(3.2);
    if (T>=62 && T<130 && !Victim.Dead && (T-62)%9==0) Key(EKeys::LeftMouseButton,true);
    if (T>=62 && T<130 && (T-62)%9==3) Key(EKeys::LeftMouseButton,false);
    if (T==130)
    {
        if (!Victim.Dead || State.Kills<1) return Fail(TEXT("kill"));
        ++FightPasses;
        if (!Victim.Body->IsSimulatingPhysics()) return Fail(TEXT("ragdoll"));
        ++FightPasses;
    }
    if (T==175)
    {
        // The body lies on the ground, and anyone near enough is running.
        const double Ground=City->GroundAt(FVector2D(DniproSpace::Location(Victim.At.X,Victim.At.Y)));
        const FVector Pelvis=Victim.Body->GetBoneLocation(TEXT("pelvis"));
        if (Pelvis.ContainsNaN() || Pelvis.Z>Ground+60.) return Fail(TEXT("fallen"));
        ++FightPasses;
        int32 Near=0,Running=0;
        for (const auto& N:Neighbours)
            if (N.Active && !N.Dead && (N.At-Victim.At).Size()<40.) { ++Near; Running+=N.Mood!=0; }
        if (Near && !Running) return Fail(TEXT("panic"));
        ++FightPasses;
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_FIGHT_OK checks=%d near=%d running=%d health=%.0f"),FightPasses,Near,Running,State.Health);
        FightTick=-1;
        FPlatformMisc::RequestExit(false);
    }
}

// Drives a little in every installed city and moves on through the list on the
// map screen, with the real keys, until it is back in the first one.
void ADniproPawn::ValidateTowns(APlayerController* PC)
{
    static int32 Visited=0;
    static double X=0,Y=0;
    const int32 T=TownTick++;
    const auto Key=[&](const FKey& K,bool Down)
    {
        PC->InputKey(FInputKeyEventArgs(nullptr,FInputDeviceId::CreateFromInternalId(0),K,
            Down?IE_Pressed:IE_Released,Down?1.f:0.f,false,FPlatformTime::Cycles64()));
    };
    const auto Picture=[&](const TCHAR* Kind)
    {
        const auto Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Survey"));
        IFileManager::Get().MakeDirectory(*Folder,true);
        FScreenshotRequest::RequestScreenshot(Folder/FString::Printf(TEXT("town_%d_%s.png"),Visited,Kind),true,false);
    };
    const auto Fail=[&](const TCHAR* Why)
    {
        UE_LOG(LogTemp,Error,TEXT("DNIPRO_TOWNS_FAIL %s city=%s"),Why,*State.Town.Slug);
        FPlatformMisc::RequestExitWithStatus(false,1);
        TownTick=-1;
    };
    const auto& Sim=State.Sim;
    if (T==60) { X=Sim.x; Y=Sim.y; Key(EKeys::W,true); }
    if (T==120)
    {
        Key(EKeys::W,false);
        const double Way=std::hypot(Sim.x-X,Sim.y-Y);
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_TOWN %s title=%s pins=%d cars=%d transit=%d roads=%d drove=%.1f"),*State.Town.Slug,
            *State.Town.Title,State.Pins.Num(),Vehicles.Num()-1,Traffic.Num(),State.Roads.Num(),Way);
        if (Way<5.) { Fail(TEXT("blocked at the start")); return; }
        Picture(TEXT("street"));
    }
    if (T==130 && Visited==State.Towns.Num())
    {
        if (!DniproSpace::Town().IsEmpty()) { Fail(TEXT("not back in the first city")); return; }
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_TOWNS_OK cities=%d"),State.Towns.Num());
        FPlatformMisc::RequestExit(false);
        TownTick=-1;
        return;
    }
    const FKey Keys[]={EKeys::M,EKeys::C,EKeys::Down,EKeys::Enter};
    for (int32 I=0;I<4;++I)
    {
        if (T==136+I*10) Key(Keys[I],true);
        if (T==139+I*10) Key(Keys[I],false);
    }
    if (T==144) { if (!State.MapOpen) { Fail(TEXT("map closed")); return; } Picture(TEXT("map")); }
    if (T==154) { if (!State.TownsOpen) { Fail(TEXT("no list of cities")); return; } }
    if (T==163) Picture(TEXT("list"));
    if (T==165) ++Visited;
    if (T==200) Fail(TEXT("the level did not change"));
}
