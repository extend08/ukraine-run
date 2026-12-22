#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "RideSound.generated.h"

class UAudioComponent;
struct FDniproRideAudio;

// Local player's engine, rolling noise and footsteps. All PCM is generated
// on demand. The audio callback never reads the pawn or the map.
UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API URideSound : public UActorComponent
{
    GENERATED_BODY()

public:
    URideSound();
    void SetLooseSurface(float Amount) { Loose = FMath::Clamp(Amount, 0.f, 1.f); }
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    UPROPERTY(Transient)
    TObjectPtr<UAudioComponent> Voice;
    TSharedPtr<FDniproRideAudio, ESPMode::ThreadSafe> Audio;
    FVector Previous = FVector::ZeroVector;
    float LastSpeed = 0, SinceStep = 0, Loose = .06f;
};
