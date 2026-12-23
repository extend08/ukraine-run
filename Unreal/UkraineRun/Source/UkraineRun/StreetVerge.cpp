#include "StreetVerge.h"

#include "DniproDistrict.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#if WITH_EDITOR
#include "StaticMeshCompiler.h"
#include "TextureCompiler.h"
#endif
#include "Misc/FileHelper.h"
#include "ProceduralMeshComponent.h"
#include "RoadRules.h"

namespace DniproVerge
{
// The 7x7 rolling window reuses each component without moving any surviving
// plants. A large city tile is an exact multiple of this 10 m planting grid.
constexpr int32 Grid = 10;
constexpr int32 Ring = 3;
constexpr int32 Side = 2*Ring+1;
constexpr int32 SlotCount = Side*Side;
constexpr int32 Zone = 140/Grid;
using FVergeValues = TArray<TSharedPtr<FJsonValue>>;

FIntPoint Cell(double X, double Y)
{
    return FIntPoint(FMath::FloorToInt(X/Grid), FMath::FloorToInt(Y/Grid));
}

int32 Slot(const FIntPoint& Id)
{
    return (Id.X%Side+Side)%Side + Side*((Id.Y%Side+Side)%Side);
}

// A grass tuft for the instanced layer: which mesh, where in the cell, how dry.
struct FTuft
{
    int32 Mesh=0;
    FTransform At;
    float Dry=0.f;
};
// Three tall clumps first, then short ones (see UStreetVerge::BeginPlay).
constexpr int32 TallTufts=3;
// Then the wide low clumps that close the sward (the carpet).
constexpr int32 LooseTufts=6;

FVector2D ReadXY(const TSharedPtr<FJsonValue>& V)
{
    const auto& Pair = V->AsArray();
    return FVector2D(Pair[0]->AsNumber(),Pair[1]->AsNumber());
}

struct FRoad
{
    FVector2D Start, Span;
    double InverseSquare, Half;

    double Edge(const FVector2D& P) const
    {
        const FVector2D Offset = P-Start;
        const double T = FMath::Clamp(FVector2D::DotProduct(Offset,Span)*InverseSquare,0.,1.);
        return (Offset-Span*T).Size()-Half;
    }
};

struct FPaving
{
    FVector2D A, B, C;
    bool Contains(const FVector2D& P) const
    {
        const double U = (B.X-A.X)*(P.Y-A.Y)-(B.Y-A.Y)*(P.X-A.X);
        const double V = (C.X-B.X)*(P.Y-B.Y)-(C.Y-B.Y)*(P.X-B.X);
        if ((U>0 && V<0) || (U<0 && V>0)) return false;
        const double W = (A.X-C.X)*(P.Y-C.Y)-(A.Y-C.Y)*(P.X-C.X);
        return (U>=0 && V>=0 && W>=0) || (U<=0 && V<=0 && W<=0);
    }
};

// A piece of lawn off the street level: a bank, a sunken terrace.
struct FSlope
{
    FVector2D A, B, C;
    double ZA, ZB, ZC;
    bool Height(const FVector2D& P,double& Z) const
    {
        const double Area=FVector2D::CrossProduct(B-A,C-A);
        const double U=FVector2D::CrossProduct(P-A,C-A)/Area,V=FVector2D::CrossProduct(B-A,P-A)/Area;
        if (U<0. || V<0. || U+V>1.) return false;
        Z=ZA+(ZB-ZA)*U+(ZC-ZA)*V;
        return true;
    }
};

// One shared vertex-colour material. Each shoot darkens at the root and has
// its own bend, width and dry tip. A broad upward normal avoids black backs
// as the camera turns around these very thin two-sided blades.
struct FPatch
{
    FProcMeshSection Buffer;
    FRandomStream Random;

    explicit FPatch(const FIntPoint& Id)
        : Random(static_cast<int32>(uint32(Id.X)*73856093u ^ uint32(Id.Y)*19349663u ^ 0x47524153u))
    {
        Buffer.bEnableCollision=false;
        Buffer.bSectionVisible=true;
        Buffer.SectionLocalBox.Init();
        Buffer.ProcVertexBuffer.Reserve(9400);
        Buffer.ProcIndexBuffer.Reserve(14500);
    }

    float Range(float Low, float High) { return Low+(High-Low)*Random.FRand(); }
    FVector Heading()
    {
        float Sn,Cs;
        FMath::SinCos(&Sn,&Cs,Random.FRand()*2.f*UE_PI);
        return FVector(Cs,Sn,0.);
    }

    uint32 Point(const FVector& P,const FLinearColor& Shade)
    {
        const int32 Id=Buffer.ProcVertexBuffer.AddDefaulted();
        FProcMeshVertex& V=Buffer.ProcVertexBuffer[Id];
        V.Position=P;
        V.Normal=FVector::UpVector;
        V.Tangent=FProcMeshTangent(FVector::ForwardVector,false);
        V.Color=Shade.ToFColor(false);
        V.Color.A=255;
        Buffer.SectionLocalBox+=P;
        return static_cast<uint32>(Id);
    }

    void Face(uint32 A,uint32 B,uint32 C)
    {
        Buffer.ProcIndexBuffer.Add(A);
        Buffer.ProcIndexBuffer.Add(B);
        Buffer.ProcIndexBuffer.Add(C);
    }

    void Shoot(const FVector& Root,const FVector& Direction,double Height,double Width,
               const FLinearColor& Tint,bool Bent)
    {
        const FVector Across(-Direction.Y*Width,Direction.X*Width,0.);
        const FVector Lean=Direction*(Height*Range(.17f,.71f))+FVector(.095*Height,.043*Height,0.);
        const FLinearColor Shade=Tint*.29f;
        uint32 A=Point(Root-Across,Shade);
        uint32 B=Point(Root+Across,Shade);
        if (Bent)
        {
            const FVector Mid=Root+Lean*.28+FVector(0.,0.,Height*.64);
            const uint32 C=Point(Mid+Across*.72,Tint*.82f);
            const uint32 D=Point(Mid-Across*.72,Tint*.82f);
            Face(A,B,C);
            Face(A,C,D);
            A=D;
            B=C;
        }
        const uint32 Tip=Point(Root+Lean+FVector(0.,0.,Height),Tint*1.21f);
        Face(A,B,Tip);
    }

    void Flower(const FVector& Root,double Height,const FLinearColor& Petal)
    {
        const FVector Stem=Root+Heading()*3.+FVector(0.,0.,Height);
        const FVector Width=Heading()*.32;
        const FLinearColor Green(.089f,.132f,.026f);
        const uint32 A=Point(Root-Width,Green*.4f);
        const uint32 B=Point(Root+Width,Green*.4f);
        const uint32 C=Point(Stem+Width*.64,Green);
        const uint32 D=Point(Stem-Width*.64,Green);
        Face(A,B,C);
        Face(A,C,D);
        const uint32 Center=Point(Stem+FVector(0.,0.,.27),FLinearColor(.89f,.41f,.028f));
        for (int32 I=0;I<5;++I)
        {
            const double Angle=I*1.256637;
            const FVector Radial(FMath::Cos(Angle),FMath::Sin(Angle),0.);
            const FVector Sideways(-Radial.Y*.93,Radial.X*.93,.0);
            const FVector P=Stem+Radial*1.72+FVector(0.,0.,Range(-.44f,.63f));
            Face(Center,Point(P-Sideways,Petal),Point(P+Sideways,Petal));
        }
    }

    void Stone(const FVector& P)
    {
        const double Size=Range(1.7f,6.7f);
        const FVector X=Heading()*Size,Y(-X.Y*.64,X.X*.64,0.);
        const FLinearColor C=FLinearColor(.31f,.25f,.185f)*Range(.55f,1.21f);
        const uint32 Base=Point(P-X,C*.64f);
        Point(P+Y,C*.52f);
        Point(P+X,C*.85f);
        Point(P-Y,C*.62f);
        Point(P+X*.16+FVector(0.,0.,.46*Size),C*1.04f);
        for (uint32 J=0;J<4;++J) Face(Base+J,Base+((J+1)%4),Base+4);
    }

    void Sapling(const FVector& P)
    {
        const double Height=Range(44.f,101.f);
        const FLinearColor Leaf(.059f,.156f,.029f);
        for (int32 Branch=0;Branch<7;++Branch)
        {
            const FVector Tip=P+Heading()*Range(12.f,32.f)+FVector(0.,0.,Height*Range(.42f,1.f));
            const FVector W=Heading()*.81;
            const uint32 T=Point(P-W,FLinearColor(.047f,.034f,.013f));
            Point(P+W,FLinearColor(.07f,.059f,.012f));
            Point(Tip,Leaf);
            Face(T,T+1,T+2);
            for (int32 J=0;J<9;++J)
            {
                const FVector Stem=P+(Tip-P)*(.42+J*.071);
                const FVector D=Heading();
                const FVector Across(-D.Y*4.1,D.X*4.1,0.);
                const FVector Length=D*Range(8.f,15.f)+FVector(0.,0.,Range(1.f,8.f));
                const FLinearColor Shade=Leaf*Range(.74f,1.32f);
                const uint32 First=Point(Stem,Shade*.45f);
                Point(Stem+Length*.42+Across,Shade);
                Point(Stem+Length+FVector(0.,0.,-2.6),Shade*1.24f);
                Point(Stem+Length*.42-Across,Shade*.81f);
                Face(First,First+1,First+2);
                Face(First,First+2,First+3);
            }
        }
    }
};
}

struct FStreetVergeData
{
    Dnipro::RoadRules Obstacles,Sunken;
    TMap<FIntPoint,TArray<DniproVerge::FSlope>> Slopes;
    TMap<FIntPoint,TArray<DniproVerge::FRoad>> Roads;
    TMap<FIntPoint,TArray<DniproVerge::FPaving>> Paved;
    TSet<FIntPoint> ReadZones;
    TArray<FIntPoint> Pending;
    FIntPoint Center{-1000,-1000};
    // The map edges, and the cells where verges grow: [First, Last).
    double West=0,South=0;
    FIntPoint First{0,0},Last{0,0};
    FIntPoint Assigned[DniproVerge::SlotCount];

    bool Load()
    {
        using namespace DniproVerge;
        const auto World=DniproSpace::Read(TEXT("world.json"));
        if (!World) return false;
        for (auto& Id:Assigned) Id=Center;
        auto AddPolygon=[this](const FVergeValues& Values,bool Low=false)
        {
            std::vector<Dnipro::Point> Points;
            Points.reserve(Values.Num());
            for (const auto& Value:Values)
            {
                const FVector2D P=ReadXY(Value);
                Points.push_back({P.X,P.Y});
            }
            (Low?Sunken:Obstacles).add(std::move(Points));
        };
        for (const TCHAR* Key:{TEXT("buildings"),TEXT("water"),TEXT("solids")})
            for (const auto& Outline:World->GetArrayField(Key)) AddPolygon(Outline->AsArray());
        AddPolygon(World->GetArrayField(TEXT("stadium")));
        // Sunken ground (details/terrace.py): grass there stands on the slopes.
        const TArray<TSharedPtr<FJsonValue>>* Holes=nullptr;
        if (World->TryGetArrayField(TEXT("holes"),Holes))
            for (const auto& Outline:*Holes) AddPolygon(Outline->AsArray(),true);
        const auto& City=*World->GetObjectField(TEXT("city"));
        for (const auto& Name:City.GetArrayField(TEXT("models")))
        {
            const auto Detail=DniproSpace::Read(TEXT("Models/")+Name->AsString()+TEXT(".json"));
            if (Detail) for (const auto& Outline:Detail->GetArrayField(TEXT("solids")))
                AddPolygon(Outline->AsArray());
        }
        // Ground kept clear although it is not on the map: a sandy foreshore, a
        // court built separately.
        for (const auto& Outline:City.GetArrayField(TEXT("keepClear"))) AddPolygon(Outline->AsArray());
        const auto& Edge=World->GetArrayField(TEXT("bounds"));
        West=Edge[0]->AsNumber(); South=Edge[1]->AsNumber();
        const FVergeValues* Limit=nullptr;
        if (!City.TryGetArrayField(TEXT("verges"),Limit) || Limit->Num()!=4) Limit=&Edge;
        First=FIntPoint(FMath::FloorToInt32((*Limit)[0]->AsNumber()/Grid),FMath::FloorToInt32((*Limit)[1]->AsNumber()/Grid));
        Last=FIntPoint(FMath::CeilToInt32((*Limit)[2]->AsNumber()/Grid),FMath::CeilToInt32((*Limit)[3]->AsNumber()/Grid));
        for (const auto& Road:World->GetArrayField(TEXT("roads")))
        {
            const auto& R=Road->AsObject();
            const double Width=R->GetNumberField(TEXT("width"));
            const bool Tram=R->GetStringField(TEXT("kind"))==TEXT("tram");
            const double Half=Tram?1.43:Width*.5+(Width>=8.?2.15:Width>=5.?.55:0.);
            const auto& Pts=R->GetArrayField(TEXT("pts"));
            for (int32 I=1;I<Pts.Num();++I)
            {
                const FVector2D A=ReadXY(Pts[I-1]), B=ReadXY(Pts[I]);
                const double Length2=(B-A).SizeSquared();
                if (Length2<.0001) continue;
                const FRoad Span{A,B-A,1./Length2,Half};
                const double Margin=Half+2.3;
                const FIntPoint Lo=Cell(FMath::Min(A.X,B.X)-Margin,FMath::Min(A.Y,B.Y)-Margin);
                const FIntPoint Hi=Cell(FMath::Max(A.X,B.X)+Margin,FMath::Max(A.Y,B.Y)+Margin);
                for (int32 X=Lo.X;X<=Hi.X;++X)
                    for (int32 Y=Lo.Y;Y<=Hi.Y;++Y) Roads.FindOrAdd(FIntPoint(X,Y)).Add(Span);
            }
        }
        return true;
    }

    // Index only low horizontal faces of the plazas and footways absent
    // from the OSM centreline data. Decode each visited district tile once.
    void ReadGround(FIntPoint Id)
    {
        using namespace DniproVerge;
        // District tiles are numbered from the map's west and south edges, not
        // from the local origin.
        const FIntPoint ZoneId(FMath::FloorToInt32((Id.X*Grid-West)/(Zone*Grid)),
                               FMath::FloorToInt32((Id.Y*Grid-South)/(Zone*Grid)));
        if (ReadZones.Contains(ZoneId)) return;
        ReadZones.Add(ZoneId);
        TArray<uint8> Bytes;
        const FString File=FString::Printf(TEXT("World/%d_%d.dmesh"),ZoneId.X,ZoneId.Y);
        if (!FFileHelper::LoadFileToArray(Bytes,*DniproSpace::Path(File)) || Bytes.Num()<8 ||
            FMemory::Memcmp(Bytes.GetData(),"DRN1",4)!=0) return;
        uint32 Sections=0;
        FMemory::Memcpy(&Sections,Bytes.GetData()+4,4);
        int64 Offset=8;
        for (uint32 I=0;I<Sections;++I)
        {
            if (Offset+36>Bytes.Num()) return;
            char Name[33]={};
            FMemory::Memcpy(Name,Bytes.GetData()+Offset,32);
            uint32 Count=0;
            FMemory::Memcpy(&Count,Bytes.GetData()+Offset+32,4);
            Offset+=36;
            const int64 End=Offset+int64(Count)*36;
            if (End>Bytes.Num() || Count%3!=0) return;
            const FString Mat=UTF8_TO_TCHAR(Name);
            if (Mat==TEXT("dkgrass"))
                for (int64 At=Offset;At<End;At+=108)
                {
                    FVector2D P[3];
                    double Z[3];
                    for (int32 N=0;N<3;++N)
                    {
                        float Raw[3];
                        FMemory::Memcpy(Raw,Bytes.GetData()+At+N*36,12);
                        P[N]=FVector2D(Raw[1]*.01+1120.,Raw[0]*.01+1120.);
                        Z[N]=Raw[2];
                    }
                    const FVector2D Mid=(P[0]+P[1]+P[2])/3.;
                    if (!Sunken.blocked(Mid.X,Mid.Y,.05) || FMath::Abs(FVector2D::CrossProduct(P[1]-P[0],P[2]-P[0]))<.001) continue;
                    const FIntPoint Min=Cell(FMath::Min3(P[0].X,P[1].X,P[2].X),FMath::Min3(P[0].Y,P[1].Y,P[2].Y));
                    const FIntPoint Max=Cell(FMath::Max3(P[0].X,P[1].X,P[2].X),FMath::Max3(P[0].Y,P[1].Y,P[2].Y));
                    for (int32 X=Min.X;X<=Max.X;++X)
                        for (int32 Y=Min.Y;Y<=Max.Y;++Y)
                            Slopes.FindOrAdd(FIntPoint(X,Y)).Add(FSlope{P[0],P[1],P[2],Z[0],Z[1],Z[2]});
                }
            if (Mat==TEXT("dkpave") || Mat==TEXT("dkpath") || Mat==TEXT("dkcourt") ||
                Mat==TEXT("dglane") || Mat==TEXT("dk38dust") || Mat==TEXT("dkroad"))
            {
                for (;Offset<End;Offset+=108)
                {
                    FVector2D P[3];
                    bool Low=true;
                    for (int32 N=0;N<3;++N)
                    {
                        float Raw[3];
                        FMemory::Memcpy(Raw,Bytes.GetData()+Offset+N*36,12);
                        P[N]=FVector2D(Raw[1]*.01+1120.,Raw[0]*.01+1120.);
                        if (Raw[2]>18.) Low=false;
                    }
                    if (!Low || FMath::Abs(FVector2D::CrossProduct(P[1]-P[0],P[2]-P[0]))<.001) continue;
                    const FIntPoint Min=Cell(FMath::Min3(P[0].X,P[1].X,P[2].X),FMath::Min3(P[0].Y,P[1].Y,P[2].Y));
                    const FIntPoint Max=Cell(FMath::Max3(P[0].X,P[1].X,P[2].X),FMath::Max3(P[0].Y,P[1].Y,P[2].Y));
                    for (int32 X=Min.X;X<=Max.X;++X)
                        for (int32 Y=Min.Y;Y<=Max.Y;++Y)
                            Paved.FindOrAdd(FIntPoint(X,Y)).Add(FPaving{P[0],P[1],P[2]});
                }
            }
            Offset=End;
        }
    }

    FProcMeshSection Generate(FIntPoint Id,TArray<DniproVerge::FTuft>& Tufts,int32 Kinds)
    {
        using namespace DniproVerge;
        if (Id.X<First.X || Id.Y<First.Y || Id.X>=Last.X || Id.Y>=Last.Y) return {};
        ReadGround(Id);
        const auto* Strips=Roads.Find(Id);
        const auto* Pavement=Paved.Find(Id);
        const auto* Banks=Slopes.Find(Id);
        // Where grass may stand and how high the ground is there.
        const auto Soil=[&](const FVector2D& P,double Radius,double& Z)
        {
            Z=0.;
            if (Obstacles.blocked(P.X,P.Y,Radius)) return false;
            if (Sunken.blocked(P.X,P.Y,Radius))
            {
                bool Found=false;
                if (Banks) for (const FSlope& B:*Banks) { double H=0.; if (B.Height(P,H) && (!Found || H>Z)) { Z=H; Found=true; } }
                return Found;
            }
            return true;
        };
        FPatch Patch(Id);
        auto& R=Patch.Random;
        // Its own stream, so the blades stay where they always were.
        FRandomStream Sprout(int32(uint32(Id.X)*2654435761u ^ uint32(Id.Y)*40503u ^ 0x54554654u));
        for (int32 I=0;I<1340;++I)
        {
            const FVector2D P((Id.X+R.FRand())*Grid,(Id.Y+R.FRand())*Grid);
            double Edge=10.;
            if (Strips) for (const FRoad& S:*Strips) Edge=FMath::Min(Edge,S.Edge(P));
            double Z=0.;
            if (Edge<.115 || !Soil(P,.18,Z)) continue;
            if (Pavement && Pavement->ContainsByPredicate([&](const FPaving& T){ return T.Contains(P); })) continue;
            const FVector Root((P.Y-Id.Y*Grid)*100.,(P.X-Id.X*Grid)*100.,Z+.06);
            if (Edge<.92 && R.FRand()<.115f) Patch.Stone(Root);
            const float Meadow=FMath::PerlinNoise2D(P*.17);
            const float Cluster=FMath::PerlinNoise2D(P*.76);
            const float Density=FMath::Clamp(.62f+Meadow*.56f+Cluster*.39f,.09f,1.f);
            if (R.FRand()>Density) continue;
            const float Dry=FMath::Clamp(.24f+FMath::PerlinNoise2D(P*.38)*.78f+
                Patch.Range(-.21f,.21f)+(Edge<.4?.18f:0.f),0.f,1.f);
            const FLinearColor Tint=FLinearColor(.054f,.15f,.019f)*(1.f-Dry)+
                FLinearColor(.35f,.269f,.066f)*Dry;
            const double Height=Patch.Range(9.f,28.f)*(.52+Density*.81)*(Edge<.35?.71:1.);
            if (Kinds>=LooseTufts && Edge>.2 && Sprout.FRand()<.24f)
            {
                const bool Tall=Density>.55f && Sprout.FRand()<.6f;
                const int32 Mesh=Tall?Sprout.RandRange(0,TallTufts-1):Sprout.RandRange(TallTufts,LooseTufts-1);
                const double Size=Tall?Sprout.FRandRange(.75f,1.25f)*(.6+Density*.6):Sprout.FRandRange(1.f,1.7f);
                Tufts.Add({Mesh,FTransform(FRotator(0.,Sprout.FRandRange(0.f,360.f),0.),
                                           Root+FVector(Sprout.FRandRange(-4.f,4.f),Sprout.FRandRange(-4.f,4.f),-.5),
                                           FVector(Size)),Dry});
            }
            const int32 Blades=R.RandRange(5,8);
            for (int32 Blade=0;Blade<Blades;++Blade)
            {
                const FVector Direction=Patch.Heading();
                Patch.Shoot(Root+Direction*Patch.Range(1.f,9.f),Direction,
                    Height*Patch.Range(.62f,1.38f),Patch.Range(.61f,1.42f),
                    Tint*Patch.Range(.71f,1.15f),Blade<2);
            }
            if (Cluster>.19f && R.FRand()<.134f && Edge>.44)
            {
                const FLinearColor Petals=R.FRand()<.81f?FLinearColor(.94f,.91f,.69f):FLinearColor(.53f,.37f,.75f);
                for (int32 K=0;K<3;++K)
                    Patch.Flower(Root+Patch.Heading()*Patch.Range(3.f,15.f),
                                 Height+Patch.Range(5.f,13.f),Petals);
            }
            if (Edge>1.3 && Density>.65f && R.FRand()<.004f && !Obstacles.blocked(P.X,P.Y,.72))
                Patch.Sapling(Root);
        }
        // The carpet: overlapping wide clumps wherever the meadow is thick
        // enough, thinning out to bare ground over a metre or two.
        for (int32 I=0;I<CarpetTries && Kinds>LooseTufts;++I)
        {
            const FVector2D P((Id.X+Sprout.FRand())*Grid,(Id.Y+Sprout.FRand())*Grid);
            const float Luck=Sprout.FRand();
            const float Meadow=FMath::PerlinNoise2D(P*.17);
            const float Cluster=FMath::PerlinNoise2D(P*.76);
            const float Cover=FMath::Clamp(.86f+Meadow*.8f+Cluster*.5f,.08f,1.f);
            if (Luck>Cover) continue;
            double Edge=10.;
            if (Strips) for (const FRoad& S:*Strips) Edge=FMath::Min(Edge,S.Edge(P));
            double Z=0.;
            if (Edge<.24 || !Soil(P,.22,Z)) continue;
            if (Pavement && Pavement->ContainsByPredicate([&](const FPaving& T){ return T.Contains(P); })) continue;
            const float Dry=FMath::Clamp(.1f+FMath::PerlinNoise2D(P*.38)*.6f+Sprout.FRandRange(-.1f,.1f)+(Edge<.5?.12f:0.f),0.f,1.f);
            const double Size=Sprout.FRandRange(.95f,1.6f)*(.6+.5*Cover)*(Edge<.5?.7:1.);
            Tufts.Add({Sprout.RandRange(LooseTufts,Kinds-1),
                FTransform(FRotator(Sprout.FRandRange(-5.f,5.f),Sprout.FRandRange(0.f,360.f),Sprout.FRandRange(-5.f,5.f)),
                    FVector((P.Y-Id.Y*Grid)*100.,(P.X-Id.X*Grid)*100.,Z-.8),FVector(Size,Size,Size*Sprout.FRandRange(.7f,1.05f))),Dry});
        }
        return MoveTemp(Patch.Buffer);
    }
    static constexpr int32 CarpetTries=2500;
};

UStreetVerge::UStreetVerge()
{
    PrimaryComponentTick.bCanEverTick=true;
    PrimaryComponentTick.TickGroup=TG_PostPhysics;
}

void UStreetVerge::BeginPlay()
{
    Super::BeginPlay();
    Foliage=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Canopy.M_Canopy"));
    if (!Foliage) Foliage=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Base.M_Base"));
    Data=MakeShared<FStreetVergeData>();
    if (!Foliage || !Data->Load()) { Data.Reset(); SetComponentTickEnabled(false); return; }
    Layers.SetNum(DniproVerge::SlotCount);
    static const TCHAR* Names[]={
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_tall_a_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_tall_b_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_tall_c_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_small_a_LOD0"),
        TEXT("grass_bermuda_01/Import/grass_bermuda_01/StaticMeshes/grass_bermuda_01_seedling_a"),
        TEXT("grass_bermuda_01/Import/grass_bermuda_01/StaticMeshes/grass_bermuda_01_seedling_d"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_large_a_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_large_b_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_large_c_LOD0"),
        TEXT("grass_medium_01/Import/grass_medium_01/StaticMeshes/grass_medium_01_mid_a_LOD0"),
        TEXT("grass_medium_02/Import/grass_medium_02/StaticMeshes/grass_medium_02_c"),
        TEXT("grass_medium_02/Import/grass_medium_02/StaticMeshes/grass_medium_02_d")};
    for (const TCHAR* Name:Names)
    {
        const FString Path=FString(TEXT("/Game/Plants/"))+Name;
        auto* Mesh=LoadObject<UStaticMesh>(nullptr,*(Path+TEXT(".")+FPaths::GetBaseFilename(Path)),nullptr,LOAD_Quiet|LOAD_NoWarn);
        if (!Mesh) { TuftMeshes.Reset(); break; }
        TuftMeshes.Add(Mesh);
        ADniproDistrict::KeepSharp(Mesh->GetMaterial(0));
    }
#if WITH_EDITOR
    if (!TuftMeshes.IsEmpty())
    {
        TArray<UStaticMesh*> Meshes;
        for (const auto& Mesh:TuftMeshes) Meshes.Add(Mesh.Get());
        FStaticMeshCompilingManager::Get().FinishCompilation(Meshes);
        FTextureCompilingManager::Get().FinishAllCompilation();
    }
#endif
    Tufts.SetNum(DniproVerge::SlotCount*TuftMeshes.Num());
}

void UStreetVerge::ShowSlot(int32 Slot,bool Visible)
{
    if (Layers[Slot]) Layers[Slot]->SetVisibility(Visible);
    const int32 Kinds=TuftMeshes.Num();
    for (int32 K=0;K<Kinds;++K)
        if (auto* Tuft=Tufts[Slot*Kinds+K].Get()) Tuft->SetVisibility(Visible && Tuft->GetInstanceCount()>0);
}

void UStreetVerge::TickComponent(float DeltaTime,ELevelTick TickType,FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime,TickType,ThisTickFunction);
    if (!Data || !GetOwner()) return;
    using namespace DniproVerge;
    const FVector At=GetOwner()->GetActorLocation();
    const FIntPoint Center=Cell(At.Y*.01+1120.,At.X*.01+1120.);
    if (Center!=Data->Center)
    {
        Data->Center=Center;
        Data->Pending.Reset();
        for (int32 N=0;N<SlotCount;++N)
        {
            const FIntPoint Diff=Data->Assigned[N]-Center;
            // Hiding rebuilds a mesh; a cell just outside may stay until its
            // slot is needed. Only what a jump left far behind goes at once.
            if (Diff.X*Diff.X+Diff.Y*Diff.Y>50) ShowSlot(N,false);
        }
        for (int32 X=-Ring;X<=Ring;++X)
        {
            for (int32 Y=-Ring;Y<=Ring;++Y)
            {
                if (X*X+Y*Y>13) continue;
                const FIntPoint Id=Center+FIntPoint(X,Y);
                const int32 Index=Slot(Id);
                if (Data->Assigned[Index]!=Id) Data->Pending.Add(Id);
                else ShowSlot(Index,true);
            }
        }
        Data->Pending.Sort([Center](const FIntPoint& A,const FIntPoint& B){
            const FIntPoint U=A-Center,V=B-Center;
            return U.X*U.X+U.Y*U.Y > V.X*V.X+V.Y*V.Y;
        });
    }
    // Nearest cells first. Keep allocations and render uploads bounded when
    // teleporting between distant neighbourhoods or driving at high speed.
    const int32 Budget=Data->Pending.Num()>12?3:1;
    for (int32 I=0;I<Budget && !Data->Pending.IsEmpty();++I)
    {
        const FIntPoint Id=Data->Pending.Pop(EAllowShrinking::No);
        const int32 Index=Slot(Id);
        Data->Assigned[Index]=Id;
        TArray<FTuft> Grass;
        FProcMeshSection Section=Data->Generate(Id,Grass,TuftMeshes.Num());
        auto& Layer=Layers[Index];
        const FVector Origin=DniproSpace::Location(Id.X*Grid,Id.Y*Grid);
        const int32 Kinds=TuftMeshes.Num();
        for (int32 K=0;K<Kinds;++K)
        {
            auto& Tuft=Tufts[Index*Kinds+K];
            TArray<FTransform> Spots;
            TArray<float> Dry;
            const FVector Pivot=ADniproDistrict::PivotShift(TuftMeshes[K]);
            for (const auto& G:Grass) if (G.Mesh==K) { Spots.Add(G.At); Spots.Last().AddToTranslation(Origin-G.At.TransformVector(Pivot)); Dry.Add(G.Dry); }
            if (!Tuft && Spots.IsEmpty()) continue;
            if (!Tuft)
            {
                Tuft=NewObject<UInstancedStaticMeshComponent>(GetOwner(),NAME_None,RF_Transient);
                Tuft->SetupAttachment(GetOwner()->GetRootComponent());
                Tuft->SetAbsolute(true,true,true);
                Tuft->SetMobility(EComponentMobility::Movable);
                Tuft->SetStaticMesh(TuftMeshes[K]);
                Tuft->SetCollisionEnabled(ECollisionEnabled::NoCollision);
                Tuft->SetCanEverAffectNavigation(false);
                Tuft->SetCastShadow(false);
                Tuft->bAffectDistanceFieldLighting=false;
                Tuft->SetCullDistances(0,4200);
                Tuft->NumCustomDataFloats=1;
                Tuft->RegisterComponent();
            }
            Tuft->ClearInstances();
            Tuft->AddInstances(Spots,false,true);
            for (int32 N=0;N<Dry.Num();++N) Tuft->SetCustomDataValue(N,0,Dry[N],false);
            // Without fresh bounds the whole component is culled as an empty box.
            Tuft->UpdateBounds();
            Tuft->MarkRenderStateDirty();
            Tuft->SetVisibility(!Spots.IsEmpty());
        }
        if (Section.ProcVertexBuffer.IsEmpty())
        {
            if (Layer) { Layer->SetVisibility(false); Layer->ClearAllMeshSections(); }
            continue;
        }
        if (!Layer)
        {
            Layer=NewObject<UProceduralMeshComponent>(GetOwner(),NAME_None,RF_Transient);
            Layer->SetupAttachment(GetOwner()->GetRootComponent());
            Layer->SetAbsolute(true,true,true);
            Layer->SetMobility(EComponentMobility::Movable);
            Layer->SetCollisionEnabled(ECollisionEnabled::NoCollision);
            Layer->SetCanEverAffectNavigation(false);
            Layer->SetCastShadow(true);
            Layer->SetMaterial(0,Foliage.Get());
            Layer->RegisterComponent();
        }
        Layer->SetWorldLocation(DniproSpace::Location(Id.X*Grid,Id.Y*Grid));
        Layer->SetProcMeshSection(0,Section);
        Layer->SetVisibility(true);
    }
}

void UStreetVerge::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    for (auto& Layer:Layers) if (IsValid(Layer.Get())) Layer->DestroyComponent();
    Layers.Reset();
    for (auto& Tuft:Tufts) if (IsValid(Tuft.Get())) Tuft->DestroyComponent();
    Tufts.Reset();
    Data.Reset();
    Super::EndPlay(EndPlayReason);
}
