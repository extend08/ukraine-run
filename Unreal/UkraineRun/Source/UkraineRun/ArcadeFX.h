#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "ArcadeFX.generated.h"

class UPointLightComponent;
class UProceduralMeshComponent;
class UNiagaraSystem;
class UNiagaraComponent;
class USoundAttenuation;
struct FDniproFXPool;

// Cosmetic, world-space effects. No collision proxies or gameplay impulses.
UCLASS(ClassGroup=(Dnipro), meta=(BlueprintSpawnableComponent))
class UKRAINERUN_API UArcadeFX : public UActorComponent
{
    GENERATED_BODY()

public:
    UArcadeFX();
    void Burst(FVector WorldOrigin, float Scale = 1.f);
    // Cosmetic callbacks from the film set. Origins are in world centimetres.
    void BreakGlass(FVector Origin, float WidthCm, FVector Outward = FVector::ZeroVector);
    void RubbleImpact(FVector Origin, float Weight01);
    void Steam(FVector Vent, FVector Slipstream,float Wear);
    void Flicker(FVector Where,FVector Out,float Size);
    // A pistol shot leaving the muzzle; a spray where a bullet or a fist
    // lands on a body (Amount 0..1); a puff of plaster or earth.
    void Muzzle(FVector Where,FVector Out);
    void Blood(FVector Where,FVector Out,float Amount);
    // A footfall on foot: a little dust on loose ground, more when running
    // or landing. Strength 0..1; Loose is the ground's looseness.
    void Footfall(FVector Foot,FVector Velocity,float Loose,float Strength);
    // Rubbish burning in a drum: thick grey smoke and flames over the rim.
    void Smolder(FVector Top,float DeltaSeconds,float Strength=1.f);
    void ResetSetEffects();

    // Ready-made Niagara systems from Epic's Niagara Examples Pack (Fab),
    // laid over the procedural effects where they exist.
    // A bullet's tracer from the muzzle to where it stopped.
    void Tracer(FVector From,FVector To);
    // A bullet landing on a surface: 0 concrete or brick, 1 metal, 2 glass,
    // 3 wood, 4 earth or asphalt. Normal faces out of the surface.
    void Impact(FVector Where,FVector Normal,FVector Dir,int32 Surface,float Amount=1.f);
    // A source that burns or smokes for as long as its owner keeps calling
    // (Key names it: a wrecked car, a drum). Kind 0 smoke plume, 1 fire.
    void Keep(int32 Key,int32 Kind,FVector Where,float Strength);

    // WorldOrigin is the midpoint of the rear contacts on the road.
    void TireTrail(FVector WorldOrigin, FVector VelocityCms, float LooseSurface01,
                   bool bScooter, float DeltaSeconds, FVector ForwardHint = FVector::ZeroVector);
    // A tyre that slides (Slip 0..1): smoke and a dark streak on hard ground,
    // earth thrown up on soft. Contact is on the road under wheel Wheel (0..3).
    void TyreSmoke(FVector Contact,FVector Velocity,float Slip,float Loose,float DeltaSeconds,int32 Wheel);
    virtual void TickComponent(float DeltaTime, ELevelTick TickType,
                               FActorComponentTickFunction* ThisTickFunction) override;

protected:
    virtual void BeginPlay() override;
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

private:
    TSharedPtr<FDniproFXPool> Pool;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UProceduralMeshComponent>> Layers;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UPointLightComponent>> Lights;
    UPROPERTY(Transient)
    TObjectPtr<UProceduralMeshComponent> Streaks;
    UPROPERTY(Transient)
    TObjectPtr<USoundAttenuation> Falloff;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UNiagaraSystem>> Systems;
    struct FKept
    {
        TWeakObjectPtr<UNiagaraComponent> Source;
        double Seen=0;
    };
    TMap<int32,FKept> Kept;
    UNiagaraComponent* Spawn(int32 System,FVector Where,FRotator Turn,float Scale=1.f) const;
};
