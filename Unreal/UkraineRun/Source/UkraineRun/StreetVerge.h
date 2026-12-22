#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "StreetVerge.generated.h"

class UMaterialInterface;
class UProceduralMeshComponent;
class UInstancedStaticMeshComponent;
class UStaticMesh;
struct FStreetVergeData;

// Stream deterministic patches of small vegetation independently from the
// district's 140 m building and tree tiles. All patch geometry is cosmetic.
UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API UStreetVerge : public UActorComponent
{
    GENERATED_BODY()

public:
    UStreetVerge();
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;
protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
private:
    TSharedPtr<FStreetVergeData> Data;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Foliage;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UProceduralMeshComponent>> Layers;
    // Ready-made grass tufts (Poly Haven, CC0) among the blades: one
    // instanced component per mesh for every slot of the window.
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> TuftMeshes;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UInstancedStaticMeshComponent>> Tufts;
    void ShowSlot(int32 Slot,bool Visible);
};
