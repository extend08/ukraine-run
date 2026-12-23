// Scanned set dressing: Quixel Megascans meshes in place of some of the
// procedural litter, chosen per kind from DniproData/scans.json:
//   {"kinds":{"bag":{"meshes":["/Game/Fab/...SM_x.SM_x"],"scale":[.9,1.2],
//             "sink":2,"tumble":true,"share":.7}}}
// Each kind takes "share" of the spots the litter generator offers it.
// Instances live per road tile and stream with that tile's litter.
#include "DniproDistrict.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/Texture2D.h"
#include "Materials/MaterialInterface.h"
#include "Dom/JsonObject.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#include "TextureCompiler.h"
#endif

void ADniproDistrict::LoadScans()
{
    ScanKinds.Reset();
    const auto Data=DniproSpace::Read(TEXT("scans.json"));
    if (!Data) return;
    const TSharedPtr<FJsonObject>* Kinds=nullptr;
    if (!Data->TryGetObjectField(TEXT("kinds"),Kinds)) return;
    for (const auto& Pair:(*Kinds)->Values)
    {
        const auto& Spec=Pair.Value->AsObject();
        if (!Spec) continue;
        FDniproScanKind Kind;
        for (const auto& Path:Spec->GetArrayField(TEXT("meshes")))
            if (auto* Mesh=LoadObject<UStaticMesh>(nullptr,*Path->AsString())) { Kind.Meshes.Add(Mesh); ScanMeshes.Add(Mesh); }
            else UE_LOG(LogTemp,Warning,TEXT("Scan mesh missing %s"),*Path->AsString());
        if (Kind.Meshes.IsEmpty()) continue;
        const TArray<TSharedPtr<FJsonValue>>* Scale=nullptr;
        if (Spec->TryGetArrayField(TEXT("scale"),Scale) && Scale->Num()==2)
        {
            Kind.MinScale=(*Scale)[0]->AsNumber();
            Kind.MaxScale=(*Scale)[1]->AsNumber();
        }
        Spec->TryGetNumberField(TEXT("sink"),Kind.Sink);
        Spec->TryGetBoolField(TEXT("tumble"),Kind.Tumble);
        Spec->TryGetNumberField(TEXT("share"),Kind.Share);
        const TArray<TSharedPtr<FJsonValue>>* Dry=nullptr;
        if (Spec->TryGetArrayField(TEXT("dry"),Dry) && Dry->Num()==2)
        {
            Kind.DryMin=(*Dry)[0]->AsNumber();
            Kind.DryMax=(*Dry)[1]->AsNumber();
        }
        if (Spec->TryGetNumberField(TEXT("cull"),Kind.Cull)) Kind.Cull*=100.;
        Spec->TryGetBoolField(TEXT("shadow"),Kind.Shadow);
        const TArray<TSharedPtr<FJsonValue>>* Pitch=nullptr;
        if (Spec->TryGetArrayField(TEXT("pitch"),Pitch) && Pitch->Num()==2)
        {
            Kind.Pitched=true;
            Kind.MinPitch=(*Pitch)[0]->AsNumber();
            Kind.MaxPitch=(*Pitch)[1]->AsNumber();
        }
        Spec->TryGetNumberField(TEXT("lift"),Kind.Lift);
        ScanKinds.Add(FName(Pair.Key),MoveTemp(Kind));
    }
#if WITH_EDITOR
    // Uncooked runs build the scanned meshes asynchronously; instances placed
    // before that finishes get empty bounds and are culled.
    if (!ScanMeshes.IsEmpty())
    {
        TArray<UStaticMesh*> Meshes;
        for (const auto& Mesh:ScanMeshes) Meshes.Add(Mesh.Get());
        FStaticMeshCompilingManager::Get().FinishCompilation(Meshes);
        FTextureCompilingManager::Get().FinishAllCompilation();
    }
#endif
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_SCANS kinds=%d"),ScanKinds.Num());
}

FVector ADniproDistrict::PivotShift(const UStaticMesh* Mesh)
{
    const FBoxSphereBounds B=Mesh->GetBounds();
    const bool Off=FMath::Abs(B.Origin.X)>B.BoxExtent.X || FMath::Abs(B.Origin.Y)>B.BoxExtent.Y;
    return Off?FVector(B.Origin.X,B.Origin.Y,0.):FVector::ZeroVector;
}

void ADniproDistrict::KeepSharp(const UMaterialInterface* Material)
{
    if (!Material) return;
    TArray<UTexture*> Maps;
    Material->GetUsedTextures(Maps);
    for (auto* Map:Maps)
        if (auto* Flat=Cast<UTexture2D>(Map)) Flat->bForceMiplevelsToBeResident=true;
}

bool ADniproDistrict::PlaceScan(FName Kind,const FVector& At,double Yaw,FRandomStream& R,double Scale,bool Always)
{
    if (!ScanBatch) return false;
    const auto* Spec=ScanKinds.Find(Kind);
    if (!Spec || (!Always && R.FRand()>Spec->Share)) return false;
    UStaticMesh* Mesh=Spec->Meshes[R.RandRange(0,Spec->Meshes.Num()-1)];
    const double S=R.FRandRange(Spec->MinScale,Spec->MaxScale)*Scale;
    const double Pitch=Spec->Pitched?R.FRandRange(float(Spec->MinPitch),float(Spec->MaxPitch)):
                       Spec->Tumble?R.FRandRange(-12.f,12.f):0.;
    const FRotator Rot(Pitch,FMath::RadiansToDegrees(Yaw),Spec->Tumble?R.FRandRange(-12.f,12.f):0.);
    auto& Set=ScanBatch->FindOrAdd(Mesh);
    Set.At.Add(FTransform(Rot,At-FVector(0,0,(Spec->Sink-Spec->Lift)*S)-Rot.RotateVector(PivotShift(Mesh)*S),FVector(S)));
    Set.Dry.Add(float(R.FRandRange(Spec->DryMin,Spec->DryMax)));
    Set.Cull=Spec->Cull;
    Set.Shadow=Spec->Shadow;
    return true;
}

void ADniproDistrict::SpawnScans(FDniproTile& Tile,TMap<UStaticMesh*,FDniproScanSet>& Batch)
{
    int32 Count=0;
    for (const auto& Pair:Batch) Count+=Pair.Value.At.Num();
    if (Count) UE_LOG(LogTemp,Verbose,TEXT("DNIPRO_SCAN_TILE %s instances=%d meshes=%d"),*Tile.File,Count,Batch.Num());
    for (auto& Pair:Batch)
    {
        auto* Comp=NewObject<UInstancedStaticMeshComponent>(this,NAME_None,RF_Transient);
        Comp->SetStaticMesh(Pair.Key);
        Comp->SetupAttachment(RootComponent);
        Comp->SetMobility(EComponentMobility::Movable);
        Comp->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Comp->SetCanEverAffectNavigation(false);
        const auto& Set=Pair.Value;
        Comp->SetCullDistances(0,int32(Set.Cull));
        Comp->bAffectDistanceFieldLighting=false;
        Comp->SetCastShadow(Set.Shadow);
        Comp->NumCustomDataFloats=1;
        Comp->RegisterComponent();
        // Stored instances are in world space; the district sits at the origin.
        Comp->AddInstances(Set.At,false,true);
        for (int32 I=0;I<Set.Dry.Num();++I) Comp->SetCustomDataValue(I,0,Set.Dry[I],false);
        Comp->UpdateBounds();
        Comp->MarkRenderStateDirty();
        Tile.Scans.Add(Comp);
    }
}

void ADniproDistrict::DropScans(FDniproTile& Tile)
{
    for (const auto& Comp:Tile.Scans) if (Comp.IsValid()) Comp->DestroyComponent();
    Tile.Scans.Reset();
}
