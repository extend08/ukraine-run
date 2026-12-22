#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "CityAudio.generated.h"

class FJsonObject;
class UAudioComponent;
class USoundAttenuation;
struct FDniproTransit;
struct FNeighbour;
struct FDniproCityBed;
struct FDniproCitySources;

UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API UCityAudio : public UActorComponent
{
    GENERATED_BODY()
public:
    UCityAudio();
    void BindDistrict(const FJsonObject& Data, const TArray<FDniproTransit>& Traffic,
                      const TArray<FNeighbour>& Neighbours);
    void SetEnabled(bool Enabled);
    void CollapseAudio(FVector Point, float Size01);
    void DebrisAudio(FVector Point, float Weight01);
    void Crash(FVector Point,float Amount);
    void ScreenPop();
    // A Makarov shot (recorded, Free Firearm Sound Library, CC0), near the
    // listener or across the district; a fist or a body landing.
    void Gunshot(FVector Point,bool Near);
    void Thud(FVector Point,float Weight);

    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Voice;
    UPROPERTY(Transient)
    TObjectPtr<USoundAttenuation> Falloff;
    TArray<TWeakObjectPtr<UAudioComponent>> ActiveImpacts, ActiveWildlife;
    TSharedPtr<FDniproCityBed, ESPMode::ThreadSafe> Bed;
    TSharedPtr<FDniproCitySources> Sources;
    bool Ambience = true;
    void Emit(const TArray<int16>& PCM, FVector Point, float Level, float Pitch, bool Impact);
};
