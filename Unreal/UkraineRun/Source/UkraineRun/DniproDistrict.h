#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ProceduralMeshComponent.h"
#include "Tasks/Task.h"
#include "DniproDistrict.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class UStaticMeshComponent;
class UInstancedStaticMeshComponent;
class UStaticMesh;
class FJsonObject;
struct FStreamableHandle;

struct FDniproPart
{
    FString Surface;
    FProcMeshSection Buffers;
};

struct FDniproPavement
{
    FVector2D Start,Forward;
    double Length,HalfWidth;
};

// A container site by an apartment block: a concrete pad, steel bins and the
// heap around them. Some burn their rubbish in an old barrel.
struct FDniproDump
{
    FVector2D At=FVector2D::ZeroVector;
    double Yaw=0;
    int32 Seed=0;
    bool Fire=false;
};

// A ready-made plant the world data places (world.json "flora").
struct FDniproFlora
{
    FName Kind;
    FVector At=FVector::ZeroVector;
    float Yaw=0.f,Scale=1.f;
};

// A spot the world data asks to dress with scanned props (world.json
// "props"): 0 a yard before its shed, 1 a garage door, 2 a garage gate on the
// lane, 3 a market stall, 4 a kiosk. Out is the heading away from the wall
// (radians in the map frame, from east counter-clockwise).
struct FDniproSpot
{
    uint8 Group=0;
    FVector2D At=FVector2D::ZeroVector;
    float Out=0.f;
};

struct FDniproTile
{
    FString File;
    FVector2D Center;
    TArray<FTransform> Plants[4];
    TArray<FDniproPavement> Roads;
    TWeakObjectPtr<UProceduralMeshComponent> City;
    TWeakObjectPtr<UProceduralMeshComponent> Trees;
    // Hidden static copies of the blocks: distance fields and cards for Lumen.
    TArray<TWeakObjectPtr<UStaticMeshComponent>> Lumen;
    TArray<TWeakObjectPtr<UStaticMeshComponent>> LumenTrees;
    // Height of the walkable surface in 50 cm cells, from the tile geometry.
    TArray<float> Ground;
    // The same cells: asphalt, slabs or concrete on top, not earth or grass.
    TBitArray<> Hard;
    // The litter comes in several pieces, so that no frame uploads it all.
    TArray<TWeakObjectPtr<UProceduralMeshComponent>> Litter;
    // Scanned meshes placed with the litter, one instanced component per mesh.
    TArray<TWeakObjectPtr<UInstancedStaticMeshComponent>> Scans;
    TArray<FDniproFlora> Flora;
    TArray<FDniproSpot> Spots;
    // Keeps the Lumen cells loading and in memory until they are placed.
    TSharedPtr<FStreamableHandle> Cells;
    bool Invalid=false,EmptyGrove=false,Sheltered=false,Littered=false;
};

struct FDniproScanKind
{
    TArray<UStaticMesh*> Meshes;
    double MinScale=1.,MaxScale=1.,Sink=0.,Share=.6;
    // Plants: how dry (0 green .. 1 straw, per instance), how far they are
    // drawn, and whether they cast shadows.
    double DryMin=0.,DryMax=0.,Cull=16000.;
    bool Tumble=false,Shadow=true;
    // Lying props: a fixed pitch range (degrees, instead of the tumble) and
    // a lift (cm, before scale) so a drum on its side rests on its rim.
    double MinPitch=0.,MaxPitch=0.,Lift=0.;
    bool Pitched=false;
};

// Instances of one scanned mesh gathered for a tile.
struct FDniproScanSet
{
    TArray<FTransform> At;
    TArray<float> Dry;
    double Cull=16000.;
    bool Shadow=true;
};

// One layer of a tile, prepared off the game thread: reading and shaping the
// geometry takes tens of milliseconds, which would show as a hitch on the move.
struct FDniproStock
{
    enum class EKind : uint8 { City,Trees,Litter };
    EKind Kind=EKind::City;
    int32 Tile=INDEX_NONE;
    TArray<FDniproPart> Parts;
    TArray<float> Ground;
    TBitArray<> Hard;
    TMap<UStaticMesh*,FDniproScanSet> Batch;
};

namespace DniproSpace
{
    inline FVector Location(double East,double North,double Height=0)
    {
        return FVector((North-1120.)*100.,(East-1120.)*100.,Height*100.);
    }
    // The running city: a folder of DniproData/Cities, or empty for the first
    // one, whose files lie in DniproData itself. -City=<folder> or the choice
    // made on the map screen.
    const FString& Town();
    void ChooseTown(const FString& Slug,bool Remember=true);
    // Folders of DniproData/Cities that are ready to open.
    TArray<FString> InstalledTowns();
    // The map, the parked cars and the light belong to a city, everything else
    // in DniproData is shared.
    FString Path(const FString& File);
    bool Exists(const FString& File);
    TSharedPtr<FJsonObject> Read(const FString& File);
    // Tiles and the road lanes that pass near each, as Load and the bake need them.
    void ReadTiles(const FJsonObject& Data,TArray<FDniproTile>& Tiles);
}

// Lives at the map origin, separate from the moving pawn. Each road tile
// and its vegetation have independent visibility and streaming distances.
UCLASS()
class UKRAINERUN_API ADniproDistrict : public AActor
{
    GENERATED_BODY()
public:
    ADniproDistrict();
    virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;
    bool Load(const FJsonObject& Data);
    void LightDistrict(bool Evening);
    void UpdateNeighborhood(const FVector& Center,bool Immediate);
    UProceduralMeshComponent* Model(const FString& File);
    TArray<UProceduralMeshComponent*> Articulate(const FString& File,const TArray<FVector>& Pivots);
    bool LoadBreakables(const FString& File, TArray<struct FSetPiece>& Pieces);
    UFUNCTION(CallInEditor,Category="Dnipro")
    void PreviewBAM();
    float GroundAt(const FVector2D& Point) const;
    bool HardAt(const FVector2D& Point) const;
    // Plant packs lay their variants out in a row around one origin, so a mesh
    // may stand metres away from its own pivot. This is how far, in the plan.
    static FVector PivotShift(const UStaticMesh* Mesh);
    // Keep the full mips of a material that is always underfoot: the streamer
    // cannot judge procedural meshes and leaves them blurred for seconds.
    static void KeepSharp(const UMaterialInterface* Material);
    const TArray<FDniproDump>& DumpSites() const { return Dumps; }
private:
    friend class ADniproPawn;
    UPROPERTY(Transient)
    TMap<FString,TObjectPtr<UMaterialInstanceDynamic>> Surfaces;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Base;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Masked;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Leaves;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> River;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Paint;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Grain;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Scans;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Textile;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Skin;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> TransitGlass;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Bark;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Windows;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> RenderedWall;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> Asphalt;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInterface> OldWindows;
    UPROPERTY(Transient)
    TObjectPtr<UMaterialInstanceDynamic> Overcast;
    UMaterialInstanceDynamic* Surface(const FString& Slug);
    TArray<FDniproTile> Tiles;
    // Benches by the entrances and in the yards (world.json "benches"): map
    // metres east, north, and the slats' heading as in src/kit.py frame().
    TArray<FVector> Benches;
    // Lays the scanned props of one spot into the tile's batch (Nineties.cpp).
    void Dress(const FDniproSpot& Spot);
    TArray<FDniproPart> Plants[4];
    TMap<FString,TArray<FString>> LumenCells;
    TArray<FString> LumenPlants;
    TArray<FDniproDump> Dumps;
    TArray<TArray<FVector2D>> Footprints;
    // Water and beach sand: nothing is scattered there.
    TArray<TArray<FVector2D>> Bare;
    TArray<int32> TileGrid;
    FVector2D GridOrigin=FVector2D::ZeroVector;
    int32 GridW=0,GridH=0;
    int32 TileAt(const FVector2D& Point) const;
    void ReadNineties(const FJsonObject& Data);
    void MapGround(const FDniproTile& Tile,FDniproStock& Stock) const;
    void Litter(FDniproTile& Tile,FDniproStock& Stock);
    // At most one stock is on its way. While it is, no tile comes or goes, so
    // the worker can read them all.
    TUniquePtr<FDniproStock> Stock;
    UE::Tasks::FTask Preparing;
    TArray<FDniproPart> Rest;
    int32 RestTile=INDEX_NONE;
    bool ReadModel(const FString& File,TArray<FDniproPart>& Parts) const;
    void Prepare(FDniproStock& Out);
    void Receive(FDniproStock& In);
    void LayRest();
    void DropLitter(FDniproTile& Tile);
    void OrderShelter(FDniproTile& Tile);
    void LoadScans();
    void SpawnScans(FDniproTile& Tile,TMap<UStaticMesh*,FDniproScanSet>& Batch);
    void DropScans(FDniproTile& Tile);
    TMap<FName,FDniproScanKind> ScanKinds;
    UPROPERTY(Transient)
    TArray<TObjectPtr<UStaticMesh>> ScanMeshes;
    TMap<UStaticMesh*,FDniproScanSet>* ScanBatch=nullptr;
public:
    // Offers a spot to the scanned meshes of one kind; true when one took it.
    // Scale multiplies the kind's own range; Always skips its share.
    bool PlaceScan(FName Kind,const FVector& At,double Yaw,FRandomStream& R,double Scale=1.,bool Always=false);
    bool HasScans() const { return ScanKinds.Num()>0; }
    bool HasKind(FName Kind) const { return ScanKinds.Contains(Kind); }
private:
    void ShelterTile(FDniproTile& Tile);
    void ShadeGrove(FDniproTile& Tile);
    void Plant(const FJsonObject& Data);
    UProceduralMeshComponent* Build(const TArray<FDniproPart>& Parts);
    void Grove(const FDniproTile& Tile,TArray<FDniproPart>& Parts) const;
};
