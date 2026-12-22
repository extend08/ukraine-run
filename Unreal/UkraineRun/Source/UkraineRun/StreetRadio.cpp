#include "StreetRadio.h"

#include "DniproDistrict.h"
#include "DniproPawn.h"
#include "Components/AudioComponent.h"
#include "Engine/World.h"
#include "GenericPlatform/GenericPlatformFile.h"
#include "HAL/FileManager.h"
#include "HAL/PlatformFileManager.h"
#include "Kismet/GameplayStatics.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"
#include "Serialization/Archive.h"
#include "Sound/SoundWaveProcedural.h"

namespace DniproRadio
{
static uint16 Little16(const uint8* P)
{
    return uint16(P[0]) | (uint16(P[1])<<8);
}

static uint32 Little32(const uint8* P)
{
    return uint32(Little16(P)) | (uint32(Little16(P+2))<<16);
}

static bool SafeName(const FString& Name,const TCHAR* Extension)
{
    return Name.EndsWith(Extension,ESearchCase::IgnoreCase) &&
        Name==FPaths::GetCleanFilename(Name) && !Name.Contains(TEXT(":")) &&
        !Name.Contains(TEXT("/")) && !Name.Contains(TEXT("\\")) &&
        !FPaths::GetBaseFilename(Name).TrimStartAndEnd().IsEmpty();
}

static bool Linked(const FString& Path)
{
    return FPlatformFileManager::Get().GetPlatformPhysical().IsSymlink(*Path)==ESymlinkResult::Symlink;
}
}

// A short, bounded queue is refilled from disk on the game thread. No file
// system operation runs on a mixer callback. Both loose and cooked files
// use Unreal's archive API so .drwave tracks can stay inside a package.
struct FDniproWaveFile
{
    TUniquePtr<FArchive> Reader;
    TArray<uint8> Block;
    int32 Channels=0, SampleRate=0, BytesPerSecond=0;
    int64 Remaining=0;

    bool Open(const FString& Path)
    {
        using namespace DniproRadio;
        Reader.Reset(IFileManager::Get().CreateFileReader(*Path,FILEREAD_Silent));
        if (!Reader || Reader->TotalSize()<44) return false;
        uint8 Header[40]={};
        Reader->Serialize(Header,12);
        if (Reader->IsError() || FMemory::Memcmp(Header,"RIFF",4) ||
            FMemory::Memcmp(Header+8,"WAVE",4)) return false;
        const int64 End=8+int64(Little32(Header+4));
        if (End<44 || End>Reader->TotalSize()) return false;
        int64 Offset=12, First=0;
        for (int32 Index=0;Index<512 && Offset+8<=End;++Index)
        {
            Reader->Seek(Offset);
            Reader->Serialize(Header,8);
            if (Reader->IsError()) return false;
            const int64 Length=Little32(Header+4);
            Offset+=8;
            if (Offset+Length>End) return false;
            if (FMemory::Memcmp(Header,"fmt ",4)==0)
            {
                if (Length<16) return false;
                Reader->Serialize(Header,FMath::Min<int64>(Length,40));
                if (Reader->IsError()) return false;
                const uint16 Tag=Little16(Header);
                if (Tag==0xfffe)
                {
                    // WAVE_FORMAT_EXTENSIBLE is PCM only for this subformat.
                    constexpr uint8 PCMGuid[]={1,0,0,0,0,0,16,0,128,0,0,170,0,56,155,113};
                    if (Length<40 || Little16(Header+16)<22 || Little16(Header+18)!=16 ||
                        FMemory::Memcmp(Header+24,PCMGuid,16)) return false;
                }
                else if (Tag!=1) return false;
                Channels=Little16(Header+2);
                const uint32 Rate=Little32(Header+4);
                if (Channels<1 || Channels>2 || Rate<8000 || Rate>192000 ||
                    Little16(Header+14)!=16 || Little16(Header+12)!=Channels*2) return false;
                SampleRate=int32(Rate);
                BytesPerSecond=SampleRate*Channels*2;
            }
            else if (FMemory::Memcmp(Header,"data",4)==0)
            {
                First=Offset;
                Remaining=Length;
            }
            if (First && BytesPerSecond) break;
            Offset+=Length+(Length&1);
        }
        if (!First || !BytesPerSecond || Remaining%(Channels*2)!=0 || Remaining<BytesPerSecond/4)
            return false;
        Reader->Seek(First);
        return !Reader->IsError();
    }

    bool Pump(USoundWaveProcedural* Wave)
    {
        // Up to 0.75 seconds of interleaved PCM, refilled only below 0.45s.
        int64 Buffered=Wave->GetAvailableAudioByteCount();
        if (Buffered>BytesPerSecond*.45) return true;
        while (Remaining && Buffered<BytesPerSecond*.75)
        {
            const int32 Bytes=int32(FMath::Min<int64>(Remaining,32768));
            Block.SetNumUninitialized(Bytes,EAllowShrinking::No);
            Reader->Serialize(Block.GetData(),Bytes);
            if (Reader->IsError()) return false;
            Remaining-=Bytes;
            Buffered+=Bytes;
            Wave->QueueAudio(Block.GetData(),Bytes);
        }
        return true;
    }
};

UStreetRadio::UStreetRadio()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostUpdateWork;
}

void UStreetRadio::BeginPlay()
{
    Super::BeginPlay();
    Folder=FPaths::ConvertRelativePathToFull(FPaths::ProjectSavedDir()/TEXT("Radio"));
    if (!DniproRadio::Linked(Folder)) IFileManager::Get().MakeDirectory(*Folder,true);
}

void UStreetRadio::RefreshPlaylist(bool IncludeLocal)
{
    using namespace DniproRadio;
    Playlist.Reset();
    TArray<FString> Names;
    const FString Radio=DniproSpace::Path(TEXT("Radio"));
    const FString Manifest=Radio/TEXT("playlist.txt");
    auto& Files=IFileManager::Get();
    const int64 Size=Files.FileSize(*Manifest);
    if (Size>0 && Size<=65536)
    {
        FString Body;
        if (FFileHelper::LoadFileToString(Body,*Manifest)) Body.ParseIntoArrayLines(Names,true);
    }
    if (Names.IsEmpty())
    {
        Files.FindFiles(Names,*(Radio/TEXT("*.drwave")),true,false);
        Names.Sort();
    }
    for (auto& Name:Names)
    {
        Name.TrimStartAndEndInline();
        if (SafeName(Name,TEXT(".drwave"))) Playlist.AddUnique(Name);
    }
    if (IncludeLocal && !Folder.IsEmpty() && !Linked(Folder))
    {
        Names.Reset();
        Files.FindFiles(Names,*(Folder/TEXT("*.wav")),true,false);
        Names.Sort();
        for (const auto& Name:Names)
            if (SafeName(Name,TEXT(".wav"))) Playlist.Add(Name);
    }
}

bool UStreetRadio::IsPlaying() const
{
    return Track.IsValid() && IsValid(Voice.Get()) && IsValid(Stream.Get());
}

FString UStreetRadio::Title() const
{
    if (!IsPlaying()) return {};
    FString Name=FPaths::GetBaseFilename(LastName);
    Name.ReplaceInline(TEXT("_"),TEXT(" "));
    return Name;
}

float UStreetRadio::TargetGain() const
{
    return InMenu?.16f:DipTime>0.f?.22f:1.f;
}

void UStreetRadio::StopTrack(bool Fade)
{
    if (Fading.IsValid()) Fading->Stop();
    if (IsValid(Voice.Get()))
    {
        if (Fade)
        {
            Fading=Voice.Get();
            Voice->FadeOut(.13f,0.f);
        }
        else Voice->Stop();
    }
    Track.Reset();
    Voice=nullptr;
    Stream=nullptr;
}

FString UStreetRadio::Advance(bool Skip)
{
    const int32 Count=Playlist.Num();
    if (Count==0)
    {
        StopTrack(true);
        return TEXT("Додай свій WAV PCM16 у Saved/Radio");
    }
    if (!GetWorld() || !GetWorld()->AllowAudioPlayback()) return TEXT("Аудіо вимкнено");
    const int32 Previous=Playlist.IndexOfByKey(LastName);
    const int32 First=Previous==INDEX_NONE?0:Previous+int32(Skip);
    for (int32 I=0;I<Count;++I)
    {
        const auto& Name=Playlist[(First+I)%Count];
        const bool Local=Name.EndsWith(TEXT(".wav"),ESearchCase::IgnoreCase);
        const FString Path=(Local?Folder:DniproSpace::Path(TEXT("Radio")))/Name;
        if (Local && (DniproRadio::Linked(Folder) || DniproRadio::Linked(Path))) continue;
        auto File=MakeShared<FDniproWaveFile>();
        if (!File->Open(Path)) continue;

        auto* Wave=NewObject<USoundWaveProcedural>(this);
        Wave->SetSampleRate(File->SampleRate);
        Wave->NumChannels=File->Channels;
        Wave->Duration=INDEFINITELY_LOOPING_DURATION;
        Wave->bLooping=true;
        Wave->VirtualizationMode=EVirtualizationMode::PlayWhenSilent;
        if (!File->Pump(Wave)) continue;
        UserGain=.01f*Percent;
        auto* Player=UGameplayStatics::CreateSound2D(this,Wave,UserGain,1.f,0.f,nullptr,false,true);
        if (!Player) continue;

        StopTrack(true);
        LastName=Name;
        Voice=Player;
        Stream=Wave;
        Track=File;
        LastGain=TargetGain();
        Voice->SetUISound(false);
        Voice->FadeIn(.21f,LastGain);
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_RADIO %s rate=%d channels=%d"),
            Local?TEXT("local"):TEXT("packaged"),File->SampleRate,File->Channels);
        return FString(TEXT("Радіо  ·  "))+Title().Left(54);
    }
    StopTrack(true);
    return TEXT("Потрібен WAV PCM 16 біт, моно або стерео");
}

FString UStreetRadio::PlayPackaged()
{
    if (GetNetMode()==NM_DedicatedServer || !GetWorld()->AllowAudioPlayback()) return {};
    RefreshPlaylist(false);
    return Playlist.IsEmpty()?FString():Advance(false);
}

FString UStreetRadio::Toggle()
{
    if (IsPlaying())
    {
        StopTrack(true);
        Playlist.Reset();
        return TEXT("Радіо вимкнено");
    }
    RefreshPlaylist(true);
    return Advance(false);
}

FString UStreetRadio::Next()
{
    RefreshPlaylist(true);
    return Advance(true);
}

FString UStreetRadio::VolumeStep(int Delta)
{
    Percent=FMath::Clamp(Percent+5*FMath::Clamp(Delta,-20,20),0,100);
    return FString::Printf(TEXT("Гучність радіо  ·  %d%%"),Percent);
}

void UStreetRadio::Duck()
{
    DipTime=2.25f;
    if (!IsPlaying()) return;
    LastGain=TargetGain();
    Voice->AdjustVolume(.05f,LastGain);
}

void UStreetRadio::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime,TickType,ThisTickFunction);
    DipTime=FMath::Max(0.f,DipTime-DeltaTime);
    if (const auto* Pawn=Cast<ADniproPawn>(GetOwner()))
        InMenu=Pawn->State.MapOpen || Pawn->State.Settings;
    if (!IsPlaying()) return;
    // UE interprets AdjustVolume(..., 0) as a stop. A muted track should
    // keep advancing, so the user's volume is independent of duck fades.
    if (UserGain!=.01f*Percent)
    {
        UserGain=FMath::FInterpConstantTo(UserGain,.01f*Percent,DeltaTime,1.2f);
        Voice->SetVolumeMultiplier(UserGain);
    }
    const float Desired=TargetGain();
    if (!FMath::IsNearlyEqual(LastGain,Desired))
    {
        Voice->AdjustVolume(Desired>LastGain?.34f:.11f,Desired);
        LastGain=Desired;
    }
    if (!Track->Pump(Stream.Get()) ||
        (Track->Remaining==0 && Stream->GetAvailableAudioByteCount()<=Track->BytesPerSecond*.08f))
    {
        Advance(true);
    }
}

void UStreetRadio::EndPlay(const EEndPlayReason::Type Reason)
{
    StopTrack(false);
    Playlist.Reset();
    Super::EndPlay(Reason);
}
