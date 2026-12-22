#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "AirLife.generated.h"

class FJsonObject;
class UProceduralMeshComponent;
struct FDniproAirData;

// Three small, world-space batches. Moving the pawn only changes which
// habitat patches are simulated, it never carries the animals with it.
UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API UAirLife : public UActorComponent
{
    GENERATED_BODY()
public:
    UAirLife();
    void SeedVerges(const FJsonObject& WorldData);
    // Rubbish heaps near the player, with ground height. Pigeons and hooded
    // crows feed there and take off when someone comes close.
    void SetFeeders(const TArray<FVector>& Spots);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
private:
    TSharedPtr<FDniproAirData> Data;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UProceduralMeshComponent>> Layers;
};
