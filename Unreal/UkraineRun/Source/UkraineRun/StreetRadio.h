#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "StreetRadio.generated.h"

class UAudioComponent;
class USoundWaveProcedural;
struct FDniproWaveFile;

// Optional local player. Call Toggle or Next to activate a user's permitted
// WAV library. Starting the game does not scan or play any files.
UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API UStreetRadio : public UActorComponent
{
    GENERATED_BODY()
public:
    UStreetRadio();
    FString PlayPackaged();
    FString Toggle();
    FString Next();
    FString VolumeStep(int Delta);
    void Duck();
    bool IsPlaying() const;
    FString Title() const;
    int32 VolumePercent() const { return Percent; }

    virtual void TickComponent(float DeltaTime,ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Voice;
    UPROPERTY(Transient)
    TObjectPtr<USoundWaveProcedural> Stream;
    TWeakObjectPtr<UAudioComponent> Fading;
    TSharedPtr<FDniproWaveFile> Track;
    FString Folder, LastName;
    TArray<FString> Playlist;
    int32 Percent=30;
    float DipTime=0.f, LastGain=0.f, UserGain=.30f;
    bool InMenu=false;
    float TargetGain() const;
    void RefreshPlaylist(bool IncludeLocal);
    FString Advance(bool Skip);
    void StopTrack(bool Fade);
};
