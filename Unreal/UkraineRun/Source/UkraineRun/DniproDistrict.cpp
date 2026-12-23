#include "DniproDistrict.h"
#include "DniproBake.h"
#include "DniproPawn.h"

#include "Dom/JsonObject.h"
#include <cmath>
#include "Components/DirectionalLightComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Components/InstancedStaticMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/AssetManager.h"
#include "Engine/StaticMesh.h"
#include "Engine/StreamableManager.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/SkyLightComponent.h"
#include "Engine/DirectionalLight.h"
#include "Engine/ExponentialHeightFog.h"
#include "Engine/SkyLight.h"
#include "Engine/Texture2D.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "ImageUtils.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/FileHelper.h"
#include "HAL/FileManager.h"
#include "Misc/Paths.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Serialization/JsonWriter.h"
#if WITH_EDITOR
#include "DistanceFieldAtlas.h"
#include "MeshCardBuild.h"
#include "MeshDescription.h"
#include "Misc/PackageName.h"
#include "StaticMeshAttributes.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"
#endif

namespace DniproSpace
{
static bool HasScan(const FString& Slug)
{
    static const TSet<FString> Labels={
        TEXT("dkroad"),TEXT("dkcourt"),TEXT("dkpath"),TEXT("dkraw"),TEXT("dkgrass"),
        TEXT("dkmason"),TEXT("dkstucco"),TEXT("dkrusset"),TEXT("dkbase"),TEXT("dkeroded"),
        TEXT("dkbroken"),TEXT("dkearth"),TEXT("dkfilth"),TEXT("dkflaked"),TEXT("dkpatina"),TEXT("dkribs"),
        TEXT("dkcon"),TEXT("dkpave")
    };
    return Labels.Contains(Slug);
}
static const TCHAR* TownSection=TEXT("UkraineRun.City");

static bool Ready(const FString& Slug)
{
    return !Slug.IsEmpty() && Slug.Len()<64 && !Slug.Contains(TEXT("..")) && !Slug.Contains(TEXT("/")) && !Slug.Contains(TEXT("\\")) &&
        FPaths::FileExists(FPaths::Combine(FPaths::ProjectContentDir(),TEXT("DniproData/Cities"),Slug,TEXT("world.json")));
}

static FString& Chosen()
{
    static FString Slug=[]{
        FString Wanted;
        if (FParse::Value(FCommandLine::Get(),TEXT("City="),Wanted))
        {
            if (!Ready(Wanted) && Wanted!=TEXT("kamianske-bam"))
                UE_LOG(LogTemp,Error,TEXT("City %s is not built. Run Add-City.cmd %s"),*Wanted,*Wanted);
        }
        else if (GConfig) GConfig->GetString(TownSection,TEXT("Folder"),Wanted,GGameUserSettingsIni);
        return Ready(Wanted)?Wanted:FString();
    }();
    return Slug;
}

const FString& Town() { return Chosen(); }

void ChooseTown(const FString& Slug,bool Remember)
{
    Chosen()=Ready(Slug)?Slug:FString();
    if (!GConfig || !Remember) return;
    GConfig->SetString(TownSection,TEXT("Folder"),*Chosen(),GGameUserSettingsIni);
    GConfig->Flush(false,GGameUserSettingsIni);
}

TArray<FString> InstalledTowns()
{
    TArray<FString> Folders;
    IFileManager::Get().FindFiles(Folders,*FPaths::Combine(FPaths::ProjectContentDir(),TEXT("DniproData/Cities/*")),false,true);
    Folders.RemoveAll([](const FString& Slug){ return !Ready(Slug); });
    Folders.Sort();
    return Folders;
}

FString Path(const FString& File)
{
    const FString Root=FPaths::Combine(FPaths::ProjectContentDir(),TEXT("DniproData"));
    if (!Town().IsEmpty())
    {
        static const TSet<FString> Own={TEXT("world"),TEXT("fleet"),TEXT("lumen"),TEXT("Models/beach"),
            TEXT("Models/lanes_detail"),TEXT("Models/street_detail"),TEXT("Models/street_bodies")};
        if (File.StartsWith(TEXT("World/")) || Own.Contains(FPaths::GetBaseFilename(File,false)))
            return FPaths::Combine(Root,TEXT("Cities"),Town(),File);
    }
    return FPaths::Combine(Root,File);
}

bool Exists(const FString& File) { return FPaths::FileExists(Path(File)); }

// A texture of the city itself, or else the one all cities share.
static FString TextureFile(const FString& Slug,bool& Shared)
{
    Shared=Town().IsEmpty();
    if (!Shared)
        for (const TCHAR* Kind:{TEXT(".jpg"),TEXT(".png")})
        {
            const FString Own=FPaths::Combine(FPaths::ProjectContentDir(),TEXT("DniproData/Cities"),Town(),TEXT("Textures"),Slug+Kind);
            if (FPaths::FileExists(Own)) return Own;
        }
    Shared=true;
    const FString Name=Path(TEXT("Textures/")+Slug);
    return Name+(FPaths::FileExists(Name+TEXT(".jpg"))?TEXT(".jpg"):TEXT(".png"));
}

// A Lumen cell by its name in lumen.json, which may start with a folder.
static FString LumenAsset(const FString& Name)
{
    return FString::Printf(TEXT("/Game/Dnipro/Lumen/%s.%s"),*Name,*FPaths::GetCleanFilename(Name));
}

TSharedPtr<FJsonObject> Read(const FString& File)
{
    FString Raw;
    TSharedPtr<FJsonObject> Data;
    if (!FFileHelper::LoadFileToString(Raw,*Path(File)) ||
        !FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Data))
        UE_LOG(LogTemp,Error,TEXT("Cannot read Dnipro data %s"),*File);
    return Data;
}

// The world textures as engine assets (Tools/import_world_textures.py):
// compressed, mipmapped and streamed. Used while the file the asset came
// from still has the size recorded in texture_assets.json; otherwise the
// caller imports the file itself.
static UTexture2D* WorldTexture(const FString& Stem,const FString& File)
{
    static TMap<FString,int64> Sizes;
    static bool Loaded=false;
    if (!Loaded)
    {
        Loaded=true;
        FString Raw;
        TSharedPtr<FJsonObject> Data;
        if (FFileHelper::LoadFileToString(Raw,*Path(TEXT("texture_assets.json"))) &&
            FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Raw),Data) && Data)
            for (const auto& Pair:Data->Values) Sizes.Add(Pair.Key,int64(Pair.Value->AsNumber()));
    }
    const int64* Size=Sizes.Find(Stem);
    if (!Size || IFileManager::Get().FileSize(*File)!=*Size) return nullptr;
    return LoadObject<UTexture2D>(nullptr,*FString::Printf(TEXT("/Game/DniproTex/%s.%s"),*Stem,*Stem),nullptr,
                                  LOAD_Quiet|LOAD_NoWarn);
}

void ReadTiles(const FJsonObject& Data,TArray<FDniproTile>& Tiles)
{
    for (const auto& Tile:Data.GetArrayField(TEXT("tiles")))
    {
        const auto& T=Tile->AsObject();
        auto& Cell=Tiles.AddDefaulted_GetRef();
        Cell.File=T->GetStringField(TEXT("file"));
        Cell.Center=FVector2D(T->GetNumberField(TEXT("x")),T->GetNumberField(TEXT("y")));
    }
    for (const auto& Item:Data.GetArrayField(TEXT("roads")))
    {
        const auto& Road=Item->AsObject();
        const double Half=50.*Road->GetNumberField(TEXT("width"));
        if (Half<225. || Road->GetStringField(TEXT("kind"))==TEXT("tram")) continue;
        const auto& Path=Road->GetArrayField(TEXT("pts"));
        FVector2D Start=FVector2D::ZeroVector;
        for (int32 I=0;I<Path.Num();++I)
        {
            const auto& XY=Path[I]->AsArray();
            const FVector2D End(DniproSpace::Location(XY[0]->AsNumber(),XY[1]->AsNumber()));
            const FVector2D Delta=End-Start;
            const double Length=Delta.Size();
            if (I>0 && Length>1.)
            {
                const FVector2D Axis=Delta/Length;
                for (auto& Tile:Tiles)
                {
                    const FVector2D From=Tile.Center-Start;
                    const double Along=FMath::Clamp(FVector2D::DotProduct(From,Axis),0.,Length);
                    if ((From-Axis*Along).SizeSquared()<10800.*10800.)
                        Tile.Roads.Add(FDniproPavement{Start,Axis,Length,Half});
                }
            }
            Start=End;
        }
    }
}

struct FPackedVertex
{
    float X,Y,Z,NX,NY,NZ,U,V;
    uint8 R,G,B,A;
};
static_assert(sizeof(FPackedVertex)==36);

// All files are little endian. Keep buffers local until we know the entire
// section fits. Only slugs generated by our exporters are valid texture keys.
static bool Decode(const FString& File,TArray<FDniproPart>& Parts)
{
    TArray<uint8> Bytes;
    if (!FFileHelper::LoadFileToArray(Bytes,*Path(File)) || Bytes.Num()<8 ||
        FMemory::Memcmp(Bytes.GetData(),"DRN1",4)!=0) return false;
    int64 Offset=4;
    auto Number=[&]() {
        uint32 Value=0;
        FMemory::Memcpy(&Value,Bytes.GetData()+Offset,4);
        Offset+=4;
        return Value;
    };
    const uint32 Sections=Number();
    if (Sections==0 || Sections>1024) return false;
    for (uint32 I=0;I<Sections;++I)
    {
        if (Offset+36>Bytes.Num()) return false;
        char Label[33]={};
        FMemory::Memcpy(Label,Bytes.GetData()+Offset,32);
        Offset+=32;
        const uint32 Count=Number();
        if (!Count || Count%3 || Offset+int64(Count)*36>Bytes.Num()) return false;
        FDniproPart& Part=Parts.AddDefaulted_GetRef();
        Part.Surface=UTF8_TO_TCHAR(Label);
        if (Part.Surface.IsEmpty() || Part.Surface.Contains(TEXT("/")) ||
            Part.Surface.Contains(TEXT("\\")) || Part.Surface.Contains(TEXT(".."))) return false;
        auto& B=Part.Buffers;
        B.bEnableCollision=false;
        B.bSectionVisible=true;
        B.SectionLocalBox.Init();
        B.ProcVertexBuffer.Reserve(Count);
        B.ProcIndexBuffer.Reserve(Count);
        for (uint32 J=0;J<Count;++J)
        {
            FPackedVertex V;
            FMemory::Memcpy(&V,Bytes.GetData()+Offset,sizeof(V));
            Offset+=sizeof(V);
            auto& Out=B.ProcVertexBuffer.AddDefaulted_GetRef();
            Out.Position=FVector(V.X,V.Y,V.Z);
            Out.Normal=FVector(V.NX,V.NY,V.NZ);
            Out.UV0=FVector2D(V.U,V.V);
            Out.Color=FLinearColor::FromSRGBColor(FColor(V.R,V.G,V.B,V.A)).ToFColor(false);
            if (Part.Surface==TEXT("dkgrass"))
            {
                Out.Color.R=uint8(Out.Color.R*.37);
                Out.Color.G=uint8(Out.Color.G*.64);
                Out.Color.B=uint8(Out.Color.B*.62);
            }
            const FVector Axis=FMath::Abs(V.NZ)>.95f?FVector::RightVector:FVector::UpVector;
            Out.Tangent=FProcMeshTangent(FVector::CrossProduct(Axis,Out.Normal).GetSafeNormal(),false);
            B.SectionLocalBox+=Out.Position;
            B.ProcIndexBuffer.Add(J);
        }
        // Reconstruct the tangent frame before splitting road faces. Reversed
        // UV islands require a flipped second axis to keep their relief lit.
        if (HasScan(Part.Surface))
        {
            auto& P=B.ProcVertexBuffer;
            for (int J=0;J+2<P.Num();J+=3)
            {
                const auto A=P[J+1].Position-P[J].Position,Bx=P[J+2].Position-P[J].Position;
                const auto U=P[J+1].UV0-P[J].UV0,V=P[J+2].UV0-P[J].UV0;
                const double Den=U.X*V.Y-V.X*U.Y;
                if (FMath::Abs(Den)<1.e-11) continue;
                const auto T=((A*V.Y-Bx*U.Y)/Den).GetSafeNormal();
                const auto Other=(Bx*U.X-A*V.X)/Den;
                const bool Flip=FVector::DotProduct(P[J].Normal^T,Other)<0.;
                for (int K=0;K<3;++K) P[J+K].Tangent=FProcMeshTangent(T,Flip);
            }
        }
    }
    return Offset==Bytes.Num();
}

// The exported asphalt spans whole city blocks. Split long triangles in the
// direction of traffic so the albedo can pick up wear across a lane without
// adding separate road decals, overlapping geometry or new material slots.
static void SplitSurface(FProcMeshSection& B,int32 A,int32 C,int32 D,
                         const FVector2D& Across,double Limit2,int32 Depth=0)
{
    auto& V=B.ProcVertexBuffer;
    const auto Size=[&](int32 I,int32 J) {
        const FVector2D Delta(V[I].Position-V[J].Position);
        return Delta.SizeSquared()+40.*FMath::Square(FVector2D::DotProduct(Delta,Across));
    };
    const double AC=Size(A,C),CD=Size(C,D),DA=Size(D,A);
    if (Depth>=24 || FMath::Max3(AC,CD,DA)<=Limit2)
    {
        B.ProcIndexBuffer.Add(A);
        B.ProcIndexBuffer.Add(C);
        B.ProcIndexBuffer.Add(D);
        return;
    }
    if (CD>AC && CD>=DA) { const int32 First=A; A=C; C=D; D=First; }
    else if (DA>AC) { const int32 First=A; A=D; D=C; C=First; }
    FProcMeshVertex Mid=V[A];
    Mid.Position=(V[A].Position+V[C].Position)*.5;
    Mid.UV0=(V[A].UV0+V[C].UV0)*.5;
    const int32 M=V.Add(Mid);
    SplitSurface(B,A,M,D,Across,Limit2,Depth+1);
    SplitSurface(B,M,C,D,Across,Limit2,Depth+1);
}

static const FDniproPavement* RoadAt(const FDniproTile& Tile,const FVector2D& Point,double& Distance)
{
    const FDniproPavement* Best=nullptr;
    double D2=850.*850.;
    for (const auto& Lane:Tile.Roads)
    {
        const FVector2D Offset=Point-Lane.Start;
        const double Along=FMath::Clamp(FVector2D::DotProduct(Offset,Lane.Forward),0.,Lane.Length);
        const double Test=(Offset-Lane.Forward*Along).SizeSquared();
        if (Test<D2) { Best=&Lane; D2=Test; }
    }
    Distance=FMath::Sqrt(D2);
    return Best;
}

static void WeatherSurface(FDniproPart& Part,const FDniproTile& Tile)
{
    const bool Asphalt=Part.Surface==TEXT("dkroad");
    const bool Lawn=Part.Surface==TEXT("dkgrass");
    auto& B=Part.Buffers;
    if (!Asphalt && !Lawn && Part.Surface!=TEXT("dkpave") && Part.Surface!=TEXT("dkpath"))
    {
        // Damp masonry and occlusion near the foot of walls and retaining blocks.
        if (B.SectionLocalBox.Min.Z<135. && B.SectionLocalBox.Max.Z>55.)
            for (auto& V:B.ProcVertexBuffer)
                if (V.Position.Z<135. && FMath::Abs(V.Normal.Z)<.42)
                {
                    const double T=FMath::Clamp(V.Position.Z/135.,0.,1.);
                    V.Color=FColor(uint8(190.+65.*T),uint8(185.+70.*T),uint8(182.+73.*T));
                }
        return;
    }
    auto& Vertices=B.ProcVertexBuffer;
    const int32 Original=Vertices.Num();
    B.ProcIndexBuffer.Reset();
    for (int32 I=0;I<Original;I+=3)
    {
        // UV0 is uploaded as half floats. Far from the origin, subtracting
        // complete texture repeats before cutting the mesh keeps neighbouring
        // road vertices distinct, without changing where the pattern wraps.
        const auto Mean=(Vertices[I].UV0+Vertices[I+1].UV0+Vertices[I+2].UV0)/3.;
        const FVector2D Whole(FMath::RoundToDouble(Mean.X),FMath::RoundToDouble(Mean.Y));
        for (int32 J=0;J<3;++J) Vertices[I+J].UV0-=Whole;
        FVector2D Across=FVector2D::ZeroVector;
        double Step=Lawn?1160.:610.;
        if (Asphalt)
        {
            const FVector2D Center((Vertices[I].Position+Vertices[I+1].Position+Vertices[I+2].Position)/3.);
            double Distance=0.;
            if (const auto* Road=RoadAt(Tile,Center,Distance))
                Across=FVector2D(-Road->Forward.Y,Road->Forward.X);
            Step=530.;
        }
        // Perimeter tiles include a distant apron beyond the extents of the map.
        if (Lawn && B.SectionLocalBox.GetSize().GetMax()>15000.) Step=3000.;
        SplitSurface(B,I,I+1,I+2,Across,Step*Step);
    }
    for (auto& V:Vertices)
    {
        const FVector2D P(V.Position);
        const double Cloud=FMath::PerlinNoise2D(P*(Lawn?.00043:.00113));
        const double Patch=FMath::PerlinNoise2D(P*(Lawn?.00131:.00351));
        if (Lawn)
        {
            const double Dry=FMath::Clamp(.40+.70*Cloud+.36*Patch,0.,1.);
            V.Color=FColor(uint8(56.+60.*Dry),uint8(113.+15.*Dry),uint8(78.+30.*Dry));
        }
        else if (Asphalt)
        {
            double Distance=0.,Track=0.,Curb=0.;
            if (const auto* Road=RoadAt(Tile,P,Distance))
            {
                const double LaneCenter=Road->HalfWidth>320.?Road->HalfWidth*.5:0.;
                const double Ruts=FMath::Abs(Distance-LaneCenter)-76.+Patch*16.;
                Track=FMath::Max(0.,1.-FMath::Square(Ruts/63.));
                Curb=FMath::Clamp(1.-(Road->HalfWidth-Distance)/75.,0.,1.);
            }
            const double Tone=FMath::Clamp(212.+Cloud*36.+Patch*20.-Track*46.-Curb*55.,88.,244.);
            V.Color=FColor(uint8(Tone*.94+Curb*11.),uint8(Tone*.97),uint8(Tone*(1.-Curb*.10)));
        }
        else
        {
            const uint8 Tone=uint8(FMath::Clamp(207.+Cloud*33.+Patch*22.,125.,248.));
            V.Color=FColor(Tone,Tone,Tone);
        }
    }
}

// Four branching sprays share the summer atlas. Index each open twig once
// and bend it a little at the middle, keeping the stem on the parent branch.
// The map exports every face flat. Sacks, pipes and posts are round things with
// few sides: average the normals over their shallow edges. Real corners, and
// anything built of big faces such as roofs and walls, stay crisp.
static void SoftenRound(FDniproPart& Part)
{
    auto& V=Part.Buffers.ProcVertexBuffer;
    TMap<FIntVector,TArray<int32,TInlineAllocator<8>>> Shared;
    TArray<double> Areas;
    Areas.SetNumZeroed(V.Num()/3);
    for (int32 K=0;K+2<V.Num();K+=3)
    {
        const FVector A=V[K].Position,B=V[K+1].Position,C=V[K+2].Position;
        if (FMath::Min3((B-A).SizeSquared(),(C-B).SizeSquared(),(A-C).SizeSquared())>35.*35.) continue;
        Areas[K/3]=FVector::CrossProduct(B-A,C-A).Size();
        for (int32 N=0;N<3;++N)
        {
            const FVector P=V[K+N].Position*4.;
            Shared.FindOrAdd(FIntVector(FMath::RoundToInt32(P.X),FMath::RoundToInt32(P.Y),FMath::RoundToInt32(P.Z))).Add(K+N);
        }
    }
    TArray<TPair<int32,FVector>> Smooth;
    for (const auto& Pair:Shared)
        for (const int32 I:Pair.Value)
        {
            FVector Sum=FVector::ZeroVector;
            for (const int32 J:Pair.Value)
                if (FVector::DotProduct(V[I].Normal,V[J].Normal)>.45) Sum+=V[J].Normal*Areas[J/3];
            if (Sum.Normalize()) Smooth.Emplace(I,Sum);
        }
    for (const auto& Pair:Smooth) V[Pair.Key].Normal=Pair.Value;
}

// The map's willows are closed hulls painted with leaves. Hang sprays of real
// ones over every face instead, stem up and narrow, as willow twigs trail.
static void HangWillow(TArray<FDniproPart>& Parts)
{
    FDniproPart Crown;
    Crown.Surface=TEXT("ue_leaves");
    auto& Out=Crown.Buffers;
    Out.bEnableCollision=false;
    Out.bSectionVisible=true;
    Out.SectionLocalBox.Init();
    FRandomStream R(60913);
    for (int32 I=Parts.Num()-1;I>=0;--I)
    {
        const bool Shade=Parts[I].Surface==TEXT("dkwshadow");
        if (!Shade && Parts[I].Surface!=TEXT("dkwillow")) continue;
        const auto V=MoveTemp(Parts[I].Buffers.ProcVertexBuffer);
        Parts.RemoveAt(I);
        for (int32 K=0;K+5<V.Num();K+=6)
        {
            // Two lower corners, then the two upper ones (details/stop.py).
            const FVector A=V[K].Position,B=V[K+1].Position,C=V[K+2].Position,D=V[K+5].Position;
            const FVector Fall=(A+B-C-D)*.5;
            const double Length=Fall.Size(),Width=((B-A).Size()+(C-D).Size())*.5;
            const bool Twig=Width<20.;
            if (Length<8. || (Twig && Shade)) continue;
            const FVector Down=(Fall/Length+FVector(0.,0.,-.9)).GetSafeNormal(1.e-6,FVector::DownVector);
            const FVector Face=FVector::CrossProduct(B-A,D-A).GetSafeNormal(1.e-6,FVector::ForwardVector);
            const int32 Count=Twig?FMath::CeilToInt32(Length/62.):FMath::FloorToInt32(Length*Width/1900.+R.FRand());
            for (int32 J=0;J<Count;++J)
            {
                const double S=Twig?(J+R.FRand()*.5)/Count:R.FRand(),T=R.FRandRange(.08f,.92f);
                const FVector Stem=FMath::Lerp(FMath::Lerp(D,C,T),FMath::Lerp(A,B,T),S)+Face*(Twig?0.:R.FRandRange(-20.f,9.f));
                const double Long=FMath::Min(double(R.FRandRange(72.f,118.f)),Stem.Z-95.);
                if (Long<25.) continue;
                const FVector Side=FVector::CrossProduct(Down,Face).GetSafeNormal(1.e-6,FVector::RightVector)
                    .RotateAngleAxis(R.FRandRange(-58.f,58.f),Down);
                const double Half=Long*R.FRandRange(.17f,.25f);
                const FVector2D Cell(R.FRand()<.5f?0.:.5,R.FRand()<.5f?0.:.5);
                const double Tone=R.FRandRange(.74f,1.04f)*(Shade?.8:1.);
                const FColor Color(uint8(160.*Tone),uint8(178.*Tone),uint8(104.*Tone));
                const FVector Normal=(Face*.62+FVector(0.,0.,.8)).GetSafeNormal();
                const int32 Start=Out.ProcVertexBuffer.Num();
                for (int32 N=0;N<4;++N)
                {
                    const bool Right=N==1 || N==2,Tip=N>=2;
                    auto& P=Out.ProcVertexBuffer.AddDefaulted_GetRef();
                    P.Position=Stem+Side*(Right?Half:-Half)+Down*(Tip?Long:0.);
                    P.Normal=Normal;
                    P.Tangent=FProcMeshTangent(Side,false);
                    P.UV0=Cell+FVector2D(Right?.5:0.,Tip?0.:.5);
                    P.Color=Color;
                    Out.SectionLocalBox+=P.Position;
                }
                Out.ProcIndexBuffer.Append({uint32(Start),uint32(Start+1),uint32(Start+2),uint32(Start),uint32(Start+2),uint32(Start+3)});
            }
        }
    }
    if (Out.ProcVertexBuffer.IsEmpty()) return;
    // The bole and the boughs are plain red timber on the map: give them bark.
    const FBox Under=Out.SectionLocalBox.ExpandBy(FVector(130.,130.,0.));
    FDniproPart Bole;
    Bole.Surface=TEXT("ue_bark");
    auto& Wood=Bole.Buffers;
    Wood.bEnableCollision=false;
    Wood.bSectionVisible=true;
    Wood.SectionLocalBox.Init();
    for (auto& Part:Parts)
    {
        if (Part.Surface!=TEXT("dkwood")) continue;
        const auto V=MoveTemp(Part.Buffers.ProcVertexBuffer);
        Part.Buffers.ProcIndexBuffer.Reset();
        Part.Buffers.ProcVertexBuffer.Reset();
        for (int32 K=0;K+2<V.Num();K+=3)
        {
            FBox Span(ForceInit);
            for (int32 N=0;N<3;++N) Span+=V[K+N].Position;
            const FVector2D Mid(Span.GetCenter());
            const bool Tree=(Span.Min.Z>170. || Span.GetSize().Z>100.) && Under.IsInsideXY(FVector(Mid,0.));
            auto& To=Tree?Wood:Part.Buffers;
            for (int32 N=0;N<3;++N)
            {
                To.ProcIndexBuffer.Add(To.ProcVertexBuffer.Num());
                auto& P=To.ProcVertexBuffer.Add_GetRef(V[K+N]);
                if (!Tree) continue;
                P.Color=FColor(92,104,112);
                Wood.SectionLocalBox+=P.Position;
            }
        }
    }
    Parts.RemoveAll([](const FDniproPart& P){ return P.Buffers.ProcVertexBuffer.IsEmpty(); });
    if (!Wood.ProcVertexBuffer.IsEmpty()) Parts.Add(MoveTemp(Bole));
    Parts.Add(MoveTemp(Crown));
}

static void CurveSprays(FDniproPart& Part)
{
    auto& B=Part.Buffers;
    if (Part.Surface==TEXT("ue_bark"))
    {
        // The wire format is triangle soup. Compact the four prototypes once
        // before the grove copies them, preserving UV seams and hard normals.
        const auto Trunk=MoveTemp(B.ProcVertexBuffer);
        B.ProcIndexBuffer.Reset(Trunk.Num());
        B.ProcVertexBuffer.Reserve(Trunk.Num()/2);
        for (const auto& V:Trunk)
        {
            const int32 Existing=B.ProcVertexBuffer.IndexOfByPredicate([&](const FProcMeshVertex& Other)
            {
                return Other.Position==V.Position && Other.Normal==V.Normal &&
                       Other.UV0==V.UV0 && Other.Color==V.Color;
            });
            B.ProcIndexBuffer.Add(Existing==INDEX_NONE?B.ProcVertexBuffer.Add(V):Existing);
        }
        return;
    }
    if (Part.Surface!=TEXT("ue_leaves") || B.ProcVertexBuffer.Num()%6!=0) return;
    const auto Flat=MoveTemp(B.ProcVertexBuffer);
    B.ProcVertexBuffer.Reserve(Flat.Num()/6*5);
    B.ProcIndexBuffer.Reset(Flat.Num()*2);
    FRandomStream Rng(94176);
    for (int32 K=0;K<Flat.Num();K+=6)
    {
        const bool TopRight=Flat[K+2].UV0.X>Flat[K].UV0.X;
        const int32 Corners[]={K,K+1,K+(TopRight?2:5),K+(TopRight?5:2)};
        const FVector Span=Flat[K+1].Position-Flat[K].Position;
        const FVector Shoot=Flat[Corners[3]].Position-Flat[K].Position;
        const FVector Fork=Flat[K].Position+.5*Span+.044*Shoot;
        FVector Out=FVector::CrossProduct(Span,Shoot).GetSafeNormal();
        if (FVector::DotProduct(Out,Flat[K].Normal)<0.) Out=-Out;
        const double Width=Rng.FRandRange(.92f,1.03f);
        const double Cup=FMath::Min(Span.Size(),Shoot.Size())*Rng.FRandRange(-.11f,.14f);
        const int32 Start=B.ProcVertexBuffer.Num();
        for (int32 J=0;J<4;++J)
        {
            auto& Leaf=B.ProcVertexBuffer.Add_GetRef(Flat[Corners[J]]);
            Leaf.Position=Fork+(Leaf.Position-Fork)*Width;
            if (J>=2) Leaf.Position+=Out*(Cup*Rng.FRandRange(-.42f,.65f));
            Leaf.Position.Z=FMath::Max(0.,Leaf.Position.Z);
            B.ProcIndexBuffer.Add(Start+J);
            B.ProcIndexBuffer.Add(Start+(J+1)%4);
            B.ProcIndexBuffer.Add(Start+4);
        }
        auto& Center=B.ProcVertexBuffer.Add_GetRef(Flat[K]);
        Center.Position=Fork+.456*Shoot*Width+Out*Cup;
        Center.Position.Z=FMath::Max(0.,Center.Position.Z);
        Center.UV0=(Flat[K].UV0+Flat[Corners[2]].UV0)*.5;
        Center.Normal=(Flat[K].Normal+Flat[Corners[2]].Normal+.26*Out).GetSafeNormal();
        const auto A=Flat[K].Color,C=Flat[Corners[2]].Color;
        Center.Color=FColor(uint8((A.R+C.R)/2),uint8((A.G+C.G)/2),uint8((A.B+C.B)/2));
    }
}
}

ADniproDistrict::ADniproDistrict()
{
    SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("MapOrigin")));
    PrimaryActorTick.bCanEverTick=false;
}

void ADniproDistrict::LightDistrict(bool Evening)
{
    UWorld* World=GetWorld();
    if (!World || !World->IsGameWorld()) return;

    for (TActorIterator<ADirectionalLight> It(World);It;++It)
    {
        auto* Sun=It->FindComponentByClass<UDirectionalLightComponent>();
        if (!Sun) continue;
        // A clear working day in August: a high, slightly warm sun between small
        // fair-weather clouds, crisp shadows, half the light from the blue sky.
        // In the evening it comes in low and golden along the blocks.
        It->SetActorRotation(Evening?FRotator(-11.5,58.,0.):FRotator(-50.,-29.,0.));
        Sun->SetIntensity(Evening?7.f:9.f);
        Sun->SetUseTemperature(true);
        Sun->SetTemperature(Evening?4200.f:5700.f);
        Sun->SetLightSourceAngle(Evening?1.f:.6f);
        Sun->SetLightSourceSoftAngle(.24f);

        // Spend the nearest cascade on wheels, feet and the first tree row.
        // The contact trace is in centimetres, independent of camera zoom.
        Sun->SetDynamicShadowDistanceMovableLight(21200.f);
        Sun->SetDynamicShadowCascades(4);
        Sun->SetCascadeDistributionExponent(3.55f);
        Sun->SetCascadeTransitionFraction(.17f);
        Sun->SetShadowDistanceFadeoutFraction(.23f);
        Sun->SetShadowBias(.41f);
        Sun->SetShadowSlopeBias(.48f);
        Sun->ContactShadowLengthInWS=true;
        Sun->ContactShadowLength=12.f;
        Sun->ContactShadowCastingIntensity=.78f;
        // Shafts through the crowns and between the blocks. Low sun scatters more.
        Sun->SetVolumetricScatteringIntensity(Evening?1.7f:1.25f);
        // Cloud shadows drift over the ground.
        Sun->bCastCloudShadows=true;
        Sun->CloudShadowStrength=.5f;
        Sun->CloudShadowOnSurfaceStrength=.5f;
        Sun->MarkRenderStateDirty();
    }

    for (TActorIterator<ASkyLight> It(World);It;++It)
    {
        auto* Sky=It->GetLightComponent();
        if (!Sky) continue;
        Sky->SetIntensity(Evening?1.5f:1.6f);
        // Slightly warm bounce from the pavement under projecting balconies.
        Sky->SetLowerHemisphereColor(FLinearColor(.062f,.056f,.047f));
    }

    for (TActorIterator<AExponentialHeightFog> It(World);It;++It)
    {
        auto* Haze=It->GetComponent();
        if (!Haze) continue;
        // Smog from stoves, trash fires and old engines: grey, a little brown.
        Haze->SetStartDistance(1200.f);
        Haze->SetFogDensity(Evening?.022f:.016f);
        Haze->SetFogHeightFalloff(.24f);
        Haze->SetFogMaxOpacity(.78f);
        Haze->SetFogInscatteringColor(Evening?FLinearColor(.34f,.31f,.3f):FLinearColor(.5f,.5f,.47f)*1.f);
        Haze->SetDirectionalInscatteringStartDistance(2350.f);
        Haze->SetDirectionalInscatteringExponent(Evening?7.f:12.f);
        Haze->SetDirectionalInscatteringColor(Evening?FLinearColor(.88f,.48f,.18f):FLinearColor(.43f,.39f,.32f)*1.f);
        // Near the camera the haze is lit by the sun and the sky, and shadowed
        // by trees and houses. Forward scattering keeps it bright toward the sun
        // and nearly clear with the sun behind.
        Haze->SetVolumetricFog(true);
        Haze->SetVolumetricFogScatteringDistribution(.76f);
        Haze->SetVolumetricFogExtinctionScale(Evening?.6f:.55f);
        Haze->SetVolumetricFogAlbedo(Evening?FColor(250,236,220):FColor(236,232,222));
        Haze->SetVolumetricFogStartDistance(Evening?350.f:700.f);
        Haze->SetVolumetricFogNearFadeInDistance(1600.f);
        Haze->SetVolumetricFogDistance(11000.f);
    }

    for (TActorIterator<AActor> It(World);It;++It)
    {
        auto* Cloud=It->FindComponentByClass<UVolumetricCloudComponent>();
        if (!Cloud || !Cloud->GetMaterial()) continue;
        if (!Overcast)
        {
            Overcast=UMaterialInstanceDynamic::Create(Cloud->GetMaterial(),this);
            Cloud->SetMaterial(Overcast);
        }
        // Small bright cumulus. Higher coverage values mean more cloud; the
        // engine defaults are coverage -0.2, density 0.008 and scale 256.
        Overcast->SetScalarParameterValue(TEXT("Cloud_GlobalCoverage"),-.2f);
        Overcast->SetScalarParameterValue(TEXT("Cloud_GlobalDensity"),.02f);
        Overcast->SetScalarParameterValue(TEXT("StormClouds"),0.f);
        Overcast->SetVectorParameterValue(TEXT("Cloud_AlbedoColor"),FLinearColor(.8f,.8f,.79f,.5f)*1.225f);
        Overcast->SetScalarParameterValue(TEXT("Layout_CloudGlobalScale"),64.f);
        Cloud->SetLayerBottomAltitude(1.6f);
        Cloud->SetLayerHeight(4.f);
    }

    // Dust and smoke in the air: several times the default aerosol load and
    // a little absorption turn the sky pale and the distance milky.
    for (TActorIterator<AActor> It(World);It;++It)
    {
        auto* Air=It->FindComponentByClass<USkyAtmosphereComponent>();
        if (!Air) continue;
        // August 2010 in the panoramas: a clear, deep blue sky over the BAM.
        Air->SetMieScatteringScale(Evening?.008f:.0055f);
        Air->SetMieAbsorptionScale(.0008f);
        Air->SetMieExponentialDistribution(1.6f);
        Air->SetRayleighScatteringScale(.0331f);
        Air->SetAerialPespectiveViewDistanceScale(1.3f);
    }
}

UMaterialInstanceDynamic* ADniproDistrict::Surface(const FString& Slug)
{
    if (const auto* Item=Surfaces.Find(Slug)) return Item->Get();
    const bool Cutout=Slug==TEXT("ue_leaves") || Slug.StartsWith(TEXT("dr_hair")) || Slug.StartsWith(TEXT("ue_bus_")) ||
                      Slug.StartsWith(TEXT("ue_tram_"));
    const bool Scan=DniproSpace::HasScan(Slug);
    const bool Cloth=Slug.StartsWith(TEXT("dr_cloth")) || Slug.StartsWith(TEXT("dr_skin")) || Slug.StartsWith(TEXT("dr_denim"));
    const bool Glass=Slug==TEXT("dkglass") || Slug==TEXT("dk42glass") || Slug==TEXT("ue_arc_glass");
    const bool Stone=Slug==TEXT("dkbrick") || Slug==TEXT("dkpave") || Slug==TEXT("dgravel");
    const bool Wall=Slug.StartsWith(TEXT("dkfac")) || Slug.StartsWith(TEXT("dk36")) ||
        Slug==TEXT("dk45sand") || Slug==TEXT("dk45low") || Slug==TEXT("dk43brick") ||
        Slug==TEXT("dkend") || Slug==TEXT("dkcon") || Slug==TEXT("dk19brick") || Slug==TEXT("dk42panel") ||
        Slug==TEXT("dkhimtile") || Slug==TEXT("dkhimwhite") || Slug==TEXT("dk14brick") || Slug==TEXT("dkdmwall") ||
        Slug==TEXT("dkatbclad") || Slug.StartsWith(TEXT("dk38g")) || Slug==TEXT("dkkidwall") || (Slug.StartsWith(TEXT("dk38p")) && Slug.Len()==6);
    const bool Road=Slug==TEXT("dkroad") || Slug==TEXT("dkcourt");
    auto* Parent=Slug==TEXT("ue_glass") && TransitGlass?TransitGlass.Get():Slug==TEXT("ue_bark") && Bark?Bark.Get():Slug==TEXT("dr_hairFace") && Skin?Skin.Get():Road && Asphalt?Asphalt.Get():Scan?Scans.Get():Glass?(OldWindows?OldWindows.Get():Windows.Get()):Cloth?Textile.Get():Wall?RenderedWall.Get():
        Stone?Grain.Get():Slug==TEXT("ue_car") || Slug.StartsWith(TEXT("uc_"))?Paint.Get():Slug==TEXT("ue_leaves")?Leaves.Get():
        Slug==TEXT("dkwater")?River.Get():Cutout?Masked.Get():Base.Get();
    auto* Mat=UMaterialInstanceDynamic::Create(Parent,this);
    if (Slug!=TEXT("white"))
    {
        bool Shared=true;
        const FString Name=DniproSpace::TextureFile(Slug,Shared);
        UTexture2D* Tex=Shared?DniproSpace::WorldTexture(Slug,Name):nullptr;
        if (!Tex && (Tex=FImageUtils::ImportFileAsTexture2D(Name))!=nullptr)
        {
            Tex->AddressX=TA_Wrap;
            Tex->AddressY=TA_Wrap;
            Tex->SRGB=true;
            Tex->UpdateResource();
        }
        if (Tex) Mat->SetTextureParameterValue(TEXT("Albedo"),Tex);
        else UE_LOG(LogTemp,Error,TEXT("Missing texture %s"),*Name);
        if (Scan)
        {
            const auto Bind=[&](const TCHAR* Kind,const TCHAR* Param){
                const auto File=DniproSpace::Path(TEXT("Textures/")+Slug+Kind);
                if (auto* Asset=DniproSpace::WorldTexture(Slug+FPaths::GetBaseFilename(Kind),File))
                {
                    Mat->SetTextureParameterValue(Param,Asset);
                    return;
                }
                auto* Map=FImageUtils::ImportFileAsTexture2D(File);
                if (!Map) { UE_LOG(LogTemp,Error,TEXT("Missing surface map %s"),*File); return; }
                Map->AddressX=TA_Wrap;
                Map->AddressY=TA_Wrap;
                Map->SRGB=true;
                Map->UpdateResource();
                Mat->SetTextureParameterValue(Param,Map);
            };
            Bind(TEXT("_nor_dx.jpg"),TEXT("SurveyNormal"));
            Bind(TEXT("_arm.jpg"),TEXT("Channels"));
        }
    }
    static const TSet<FString> Underfoot={TEXT("dkroad"),TEXT("dkcourt"),TEXT("dkpave"),TEXT("dkpath"),
        TEXT("dkgrass"),TEXT("dkearth"),TEXT("dkcurb"),TEXT("dgravel"),TEXT("ue_leaves"),TEXT("ue_bark")};
    if (Underfoot.Contains(Slug)) KeepSharp(Mat);
    Surfaces.Add(Slug,Mat);
    return Mat;
}

UProceduralMeshComponent* ADniproDistrict::Build(const TArray<FDniproPart>& Parts)
{
    if (Parts.IsEmpty()) return nullptr;
    auto* Mesh=NewObject<UProceduralMeshComponent>(this,NAME_None,RF_Transient);
    Mesh->SetupAttachment(RootComponent);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetCanEverAffectNavigation(false);
    for (int32 I=0;I<Parts.Num();I++)
    {
        Mesh->SetProcMeshSection(I,Parts[I].Buffers);
        Mesh->SetMaterial(I,Surface(Parts[I].Surface));
    }
    Mesh->RegisterComponent();
    return Mesh;
}

bool ADniproDistrict::ReadModel(const FString& File,TArray<FDniproPart>& Parts) const
{
    if (DniproSpace::Decode(File,Parts))
    {
        if (File.StartsWith(TEXT("World/")))
        {
            for (auto& Part:Parts) DniproSpace::SoftenRound(Part);
            DniproSpace::HangWillow(Parts);
        }
        if (File.StartsWith(TEXT("World/")))
            if (const auto* Tile=Tiles.FindByPredicate([&](const FDniproTile& T){return T.File==File;}))
                for (auto& Part:Parts) DniproSpace::WeatherSurface(Part,*Tile);
        return true;
    }
    UE_LOG(LogTemp,Error,TEXT("Missing or invalid Dnipro mesh %s"),*File);
    Parts.Reset();
    return false;
}

UProceduralMeshComponent* ADniproDistrict::Model(const FString& File)
{
    TArray<FDniproPart> Parts;
    return ReadModel(File,Parts)?Build(Parts):nullptr;
}

TArray<UProceduralMeshComponent*> ADniproDistrict::Articulate(const FString& File,const TArray<FVector>& Pivots)
{
    TArray<FDniproPart> Source;
    TArray<UProceduralMeshComponent*> Result;
    if (!DniproSpace::Decode(File,Source) || Source.Num()!=Pivots.Num()) return Result;
    for (int32 I=0;I<Source.Num();++I)
    {
        auto& Buffer=Source[I].Buffers;
        Buffer.SectionLocalBox.Init();
        for (auto& Vertex:Buffer.ProcVertexBuffer)
        {
            Vertex.Position-=Pivots[I];
            Buffer.SectionLocalBox+=Vertex.Position;
        }
        TArray<FDniproPart> Part;
        Part.Add(MoveTemp(Source[I]));
        auto* Mesh=Build(Part);
        Mesh->SetVisibility(false);
        Result.Add(Mesh);
    }
    return Result;
}

bool ADniproDistrict::LoadBreakables(const FString& File,TArray<FSetPiece>& Pieces)
{
    const auto Meta=DniproSpace::Read(File+TEXT(".json"));
    TArray<FDniproPart> Parts;
    if (!Meta || !DniproSpace::Decode(File+TEXT(".dmesh"),Parts)) return false;
    const auto& Rows=Meta->GetArrayField(TEXT("bodies"));
    int32 Index=0;
    for (const auto& Row:Rows)
    {
        const auto& B=Row->AsObject();
        const int32 N=int32(B->GetNumberField(TEXT("count")));
        if (N<1 || N>Parts.Num()-Index || B->GetArrayField(TEXT("hull")).Num()<4) return false;
        Index+=N;
    }
    if (Index!=Parts.Num()) return false;
    auto XYZ=[](const TArray<TSharedPtr<FJsonValue>>& V){
        return FVector(V[0]->AsNumber(),V[1]->AsNumber(),V[2]->AsNumber());
    };
    Index=0;
    for (const auto& Row:Rows)
    {
        const auto& B=Row->AsObject();
        auto& Chunk=Pieces.AddDefaulted_GetRef();
        Chunk.Pivot=XYZ(B->GetArrayField(TEXT("xyz")));
        Chunk.Kind=B->GetStringField(TEXT("kind"));
        Chunk.Glass=B->GetBoolField(TEXT("glass"));
        Chunk.Area=B->GetNumberField(TEXT("weight"));
        Chunk.Anchored=Chunk.Kind==TEXT("plinth");
        TArray<FVector> Hull;
        for (const auto& Point:B->GetArrayField(TEXT("hull"))) Hull.Add(XYZ(Point->AsArray()));
        const int32 N=int32(B->GetNumberField(TEXT("count")));
        auto* Body=NewObject<UProceduralMeshComponent>(this,NAME_None,RF_Transient);
        Chunk.Mesh=Body;
        Body->SetVisibility(false);
        Body->SetMobility(EComponentMobility::Movable);
        Body->SetWorldLocation(Chunk.Pivot);
        Body->SetCanEverAffectNavigation(false);
        Body->SetGenerateOverlapEvents(false);
        Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Body->SetCollisionObjectType(ECC_PhysicsBody);
        Body->SetCollisionResponseToAllChannels(ECR_Ignore);
        Body->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
        Body->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
        Body->bUseComplexAsSimpleCollision=false;
        Body->bUseAsyncCooking=false;
        for (int32 J=0;J<N;++J)
        {
            const auto& Part=Parts[Index++];
            Body->SetProcMeshSection(J,Part.Buffers);
            Body->SetMaterial(J,Surface(Part.Surface));
        }
        Body->AddCollisionConvexMesh(MoveTemp(Hull));
        Body->SetLinearDamping(.34f);
        Body->SetAngularDamping(.56f);
        Body->RegisterComponent();
        Body->SetMassOverrideInKg(NAME_None,float(FMath::Clamp(Chunk.Area*145.,12.,250.)),true);
    }
    return Pieces.Num()>0;
}

void ADniproDistrict::Plant(const FJsonObject& Data)
{
    FRandomStream Random(43836);
    const TArray<TSharedPtr<FJsonValue>>* Spots=nullptr;
    if (Data.TryGetArrayField(TEXT("props"),Spots))
        for (const auto& Value:*Spots)
        {
            const auto& S=Value->AsArray();
            if (S.Num()!=4) continue;
            static const TCHAR* Groups[]={TEXT("yard"),TEXT("garage"),TEXT("gate"),TEXT("stall"),TEXT("kiosk")};
            const FString Name=S[0]->AsString();
            int32 Group=INDEX_NONE;
            for (int32 G=0;G<5;++G) if (Name==Groups[G]) Group=G;
            if (Group==INDEX_NONE) continue;
            const FVector At=DniproSpace::Location(S[1]->AsNumber(),S[2]->AsNumber());
            auto* Cell=Tiles.FindByPredicate([&](const FDniproTile& T){
                return FMath::Abs(T.Center.X-At.X)<=7000. && FMath::Abs(T.Center.Y-At.Y)<=7000.;
            });
            if (Cell) Cell->Spots.Add({uint8(Group),FVector2D(At.X,At.Y),float(S[3]->AsNumber())});
        }
    // (Called for the city and again for the beach: benches only add up.)
    const TArray<TSharedPtr<FJsonValue>>* Seats=nullptr;
    if (Data.TryGetArrayField(TEXT("benches"),Seats))
        for (const auto& Value:*Seats)
        {
            const auto& B=Value->AsArray();
            if (B.Num()==3) Benches.Add(FVector(B[0]->AsNumber(),B[1]->AsNumber(),B[2]->AsNumber()));
        }
    const TArray<TSharedPtr<FJsonValue>>* Flora=nullptr;
    if (Data.TryGetArrayField(TEXT("flora"),Flora))
        for (const auto& Value:*Flora)
        {
            const auto& F=Value->AsArray();
            if (F.Num()!=6) continue;
            const FVector At=DniproSpace::Location(F[1]->AsNumber(),F[2]->AsNumber(),F[3]->AsNumber());
            auto* Cell=Tiles.FindByPredicate([&](const FDniproTile& T){
                return FMath::Abs(T.Center.X-At.X)<=7000. && FMath::Abs(T.Center.Y-At.Y)<=7000.;
            });
            if (Cell) Cell->Flora.Add({FName(F[0]->AsString()),At,float(F[4]->AsNumber()),float(F[5]->AsNumber())});
        }
    // A tree on the very edge of the map belongs to the last tile.
    double North=-1.e9,East=-1.e9;
    for (const auto& T:Tiles) { North=FMath::Max(North,T.Center.X+6999.); East=FMath::Max(East,T.Center.Y+6999.); }
    for (const auto& Value:Data.GetArrayField(TEXT("trees")))
    {
        const auto& R=Value->AsArray();
        const double X=R[0]->AsNumber(),Y=R[1]->AsNumber(),H=R[2]->AsNumber();
        const int32 Kind=int32(R[3]->AsNumber());
        const int32 Species=Kind==7?2:H<3.25?3:((Kind==4||Kind==1)&&H>=12)?1:0;
        const FVector At=DniproSpace::Location(X,Y);
        const auto Cell=Tiles.FindByPredicate([&](const FDniproTile& T){
            return FMath::Abs(T.Center.X-FMath::Min(At.X,North))<=7000. &&
                FMath::Abs(T.Center.Y-FMath::Min(At.Y,East))<=7000.;
        });
        if (Cell)
        {
            const double Width=H*Random.FRandRange(.89f,1.16f);
            const double Yaw=Random.FRandRange(0,360);
            const double Shape=FMath::Sin(X*.47+Y*1.71);
            Cell->Plants[Species].Emplace(FRotator(0,Yaw,0),
                At,FVector(Width*(1.+.13*Shape),Width*(1.-.08*Shape),H));
        }
    }
}

void ADniproDistrict::Grove(const FDniproTile& Tile,TArray<FDniproPart>& Parts) const
{
    for (int32 I=0;I<4;++I)
    {
        if (Tile.Plants[I].IsEmpty()) continue;
        for (const auto& Part:Plants[I])
        {
            auto& Merge=Parts.AddDefaulted_GetRef();
            Merge.Surface=Part.Surface;
            auto& B=Merge.Buffers;
            B.SectionLocalBox.Init();
            B.bEnableCollision=false;
            B.bSectionVisible=true;
            const int32 Count=Part.Buffers.ProcVertexBuffer.Num()*Tile.Plants[I].Num();
            B.ProcVertexBuffer.Reserve(Count);
            B.ProcIndexBuffer.Reserve(Part.Buffers.ProcIndexBuffer.Num()*Tile.Plants[I].Num());
            const bool Foliage=Part.Surface==TEXT("ue_leaves");
            const auto& Prototype=Part.Buffers.ProcVertexBuffer;
            for (const auto& Placement:Tile.Plants[I])
            {
                const double Variety=.5+.5*std::sin(Placement.GetLocation().X*.91+Placement.GetLocation().Y*.37);
                const double Warmth=.5+.5*std::sin(Placement.GetLocation().X*.027-Placement.GetLocation().Y*.013);
                const double Lean=(Variety-.5)*(I==3?.19:.116);
                const double TintR=.76+.23*Warmth,TintG=.84+.15*Variety,TintB=.99-.19*Warmth;
                const double Sway=.085*FMath::Sin(Placement.GetLocation().Y*.0071);
                const int32 Start=B.ProcVertexBuffer.Num();
                for (const auto Index:Part.Buffers.ProcIndexBuffer)
                    B.ProcIndexBuffer.Add(Start+Index);
                for (const auto& V:Prototype)
                {
                    auto& New=B.ProcVertexBuffer.Add_GetRef(V);
                    FVector Local=V.Position;
                    New.Normal=Placement.TransformVectorNoScale(V.Normal);
                    if (Foliage)
                    {
                        const double Height=FMath::Clamp(Local.Z*.01,0.,1.);
                        const double Sun=.73+.27*Height;
                        New.Color.R=uint8(New.Color.R*Sun*TintR);
                        New.Color.G=uint8(New.Color.G*Sun*TintG);
                        New.Color.B=uint8(New.Color.B*Sun*TintB);
                        const FVector Crown=Placement.TransformVectorNoScale(
                            FVector(Local.X,Local.Y,Local.Z-(I==3?40.:58.))).GetSafeNormal();
                        New.Normal=(New.Normal*.53+Crown*.48+FVector(0,0,.87)).GetSafeNormal();
                    }
                    else if (V.Color.R>=228 && V.Color.G>=226 && V.Color.B<232)
                    {
                        // Lime on the lower trunk (tools/unreal/whitewash.py), weathered a little.
                        const double Lime=.84+.12*Variety;
                        New.Color.R=uint8(New.Color.R*Lime);
                        New.Color.G=uint8(New.Color.G*Lime);
                        New.Color.B=uint8(New.Color.B*Lime*.97);
                    }
                    else
                    {
                        const double Wood=(.77+.21*Variety)*(.56+.44*FMath::Clamp(Local.Z*.074,0.,1.));
                        New.Color.R=uint8(New.Color.R*Wood*.71);
                        New.Color.G=uint8(New.Color.G*Wood*.86);
                        New.Color.B=uint8(New.Color.B*Wood);
                    }
                    Local.X+=Lean*Local.Z;
                    Local.Y+=Sway*Local.Z*Local.Z*.01;
                    New.Position=Placement.TransformPosition(Local);
                    New.Tangent.TangentX=Placement.TransformVectorNoScale(V.Tangent.TangentX);
                    B.SectionLocalBox+=New.Position;
                }
            }
        }
    }
}

bool ADniproDistrict::Load(const FJsonObject& Data)
{
    if (!Tiles.IsEmpty()) return true;
    LightDistrict(false);
    Base=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Base.M_Base"));
    Masked=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Masked.M_Masked"));
    Leaves=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Canopy.M_Canopy"));
    River=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_River.M_River"));
    Paint=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Lacquer.M_Lacquer"));
    Scans=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Scanned.M_Scanned"));
    Textile=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Textile.M_Textile"));
    // Optional: faces fall back to the plain cut-out material without it.
    Skin=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Skin.M_Skin"));
    TransitGlass=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_TransitGlass.M_TransitGlass"));
    Bark=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Bark.M_Bark"));
    Windows=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_WindowPane.M_WindowPane"));
    RenderedWall=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_RenderedWall.M_RenderedWall"));
    Grain=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Grain.M_Grain"));
    // Nineties wear; the older materials stand in when these are missing.
    Asphalt=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Asphalt.M_Asphalt"));
    OldWindows=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_WindowOld.M_WindowOld"));
    if (!Base || !Masked || !Leaves || !River || !Paint || !Grain || !Scans || !Textile || !Windows || !RenderedWall)
    {
        UE_LOG(LogTemp,Error,TEXT("Run Start.cmd to prepare Dnipro materials"));
        return false;
    }
    DniproSpace::ReadTiles(Data,Tiles);
    ReadNineties(Data);
    LoadScans();
    // Hidden copies of the blocks for Lumen, baked by Tools/lumen_proxies.py.
    // Without them the game still runs, lit by screen traces and the sky only.
    if (DniproSpace::Exists(TEXT("lumen.json")))
        if (const auto Cells=DniproSpace::Read(TEXT("lumen.json")))
            for (const auto& Item:Cells->GetObjectField(TEXT("tiles"))->Values)
            {
                auto& Names=LumenCells.Add(Item.Key);
                for (const auto& Name:Item.Value->AsArray()) Names.Add(Name->AsString());
            }
    if (DniproSpace::Exists(TEXT("lumen.json")))
        if (const auto Cells=DniproSpace::Read(TEXT("lumen.json")))
        {
            const TArray<TSharedPtr<FJsonValue>>* Kinds=nullptr;
            if (Cells->TryGetArrayField(TEXT("plants"),Kinds))
                for (const auto& Name:*Kinds) LumenPlants.Add(Name->AsString());
        }
    const TCHAR* Names[]={TEXT("tree_lush"),TEXT("poplar"),TEXT("stump"),TEXT("bush_lush")};
    for (int32 I=0;I<4;I++)
    {
        if (!DniproSpace::Decode(FString::Printf(TEXT("Models/%s.dmesh"),Names[I]),Plants[I])) return false;
        for (auto& Part:Plants[I]) DniproSpace::CurveSprays(Part);
    }
    Plant(Data);
    // Finished models a city adds to its tiles, with their own plants.
    if (!Model(TEXT("Models/street_detail.dmesh"))) return false;
    for (const auto& Name:Data.GetObjectField(TEXT("city"))->GetArrayField(TEXT("models")))
    {
        const FString File=TEXT("Models/")+Name->AsString();
        const auto Extra=DniproSpace::Read(File+TEXT(".json"));
        if (Extra && Extra->HasField(TEXT("trees"))) Plant(*Extra);
        if (!Model(File+TEXT(".dmesh"))) return false;
    }
    return true;
}

void ADniproDistrict::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    if (Preparing.IsValid()) Preparing.Wait();
    Stock.Reset();
    Super::EndPlay(EndPlayReason);
}

// Runs on a worker. Touches no component and only reads the tiles.
void ADniproDistrict::Prepare(FDniproStock& Out)
{
    auto& T=Tiles[Out.Tile];
    if (Out.Kind==FDniproStock::EKind::City)
    {
        if (ReadModel(T.File,Out.Parts)) MapGround(T,Out);
    }
    else if (Out.Kind==FDniproStock::EKind::Trees) Grove(T,Out.Parts);
    else Litter(T,Out);
}

void ADniproDistrict::Receive(FDniproStock& In)
{
    auto& T=Tiles[In.Tile];
    if (In.Kind==FDniproStock::EKind::City)
    {
        T.City=Build(In.Parts);
        T.Invalid=!T.City.IsValid();
        T.Ground=MoveTemp(In.Ground);
        T.Hard=MoveTemp(In.Hard);
    }
    else if (In.Kind==FDniproStock::EKind::Trees)
    {
        T.Trees=Build(In.Parts);
        T.EmptyGrove=!T.Trees.IsValid();
        if (!T.EmptyGrove) ShadeGrove(T);
    }
    else
    {
        T.Littered=true;
        DropScans(T);
        SpawnScans(T,In.Batch);
        Rest=MoveTemp(In.Parts);
        RestTile=In.Tile;
    }
}

// One more piece of the litter that has arrived.
void ADniproDistrict::LayRest()
{
    auto* Mesh=Build({Rest.Pop(EAllowShrinking::No)});
    if (!Mesh) return;
    Mesh->SetCullDistance(26000.f);
    Mesh->bAffectDistanceFieldLighting=false;
    Tiles[RestTile].Litter.Add(Mesh);
}

void ADniproDistrict::DropLitter(FDniproTile& Tile)
{
    for (const auto& Mesh:Tile.Litter) if (Mesh.IsValid()) Mesh->DestroyComponent();
    Tile.Litter.Reset();
    Tile.Littered=false;
    DropScans(Tile);
}

void ADniproDistrict::UpdateNeighborhood(const FVector& Center,bool Immediate)
{
    if (Stock)
    {
        if (!Immediate && !Preparing.IsCompleted()) return;
        Preparing.Wait();
        const TUniquePtr<FDniproStock> Done=MoveTemp(Stock);
        Receive(*Done);
        if (!Immediate) return;
    }
    while (!Rest.IsEmpty())
    {
        LayRest();
        if (!Immediate) return;
    }
    const FVector2D Here(Center.X,Center.Y);
    TArray<int32> Needed;
    for (int32 I=0;I<Tiles.Num();I++)
    {
        auto& T=Tiles[I];
        const double D=FVector2D::Distance(Here,T.Center);
        if (D>55500. && T.City.IsValid())
        {
            T.City->DestroyComponent();
            for (const auto& Copy:T.Lumen) if (Copy.IsValid()) Copy->DestroyComponent();
            T.Lumen.Reset();
            T.Cells.Reset();
            T.Sheltered=false;
            T.Ground.Empty();
            T.Hard.Empty();
        }
        if ((D>30000. || !T.City.IsValid()) && T.Littered) DropLitter(T);
        if (D>38000. && T.Trees.IsValid())
        {
            T.Trees->DestroyComponent();
            for (const auto& Copy:T.LumenTrees) if (Copy.IsValid()) Copy->DestroyComponent();
            T.LumenTrees.Reset();
        }
        if (!T.Invalid && ((D<48000. && !T.City.IsValid()) ||
                           (D<30500. && !T.EmptyGrove && !T.Trees.IsValid()) ||
                           (T.City.IsValid() && !T.Sheltered) ||
                           (D<24000. && !T.Littered))) Needed.Add(I);
    }
    Needed.Sort([&](int32 A,int32 B) {
        return (Tiles[A].Center-Here).SizeSquared() < (Tiles[B].Center-Here).SizeSquared();
    });
    for (const int32 I:Needed)
    {
        auto& T=Tiles[I];
        const double D=FVector2D::Distance(Here,T.Center);
        // Now, when all must be there at once; otherwise one thing a frame.
        auto Fetch=[&](FDniproStock::EKind Kind)
        {
            auto Order=MakeUnique<FDniproStock>();
            Order->Kind=Kind;
            Order->Tile=I;
            if (Immediate)
            {
                Prepare(*Order);
                Receive(*Order);
                while (!Rest.IsEmpty()) LayRest();
                return;
            }
            Stock=MoveTemp(Order);
            Preparing=UE::Tasks::Launch(UE_SOURCE_LOCATION,[this,Out=Stock.Get()]{ Prepare(*Out); },
                                        UE::Tasks::ETaskPriority::BackgroundNormal);
        };
        if (!T.City.IsValid())
        {
            if (!Immediate) OrderShelter(T);
            Fetch(FDniproStock::EKind::City);
            if (!Immediate) return;
        }
        if (T.City.IsValid() && !T.Sheltered && (Immediate || !T.Cells || T.Cells->HasLoadCompleted()))
        {
            ShelterTile(T);
            T.Sheltered=true;
            T.Cells.Reset();
            if (!Immediate) return;
        }
        if (!T.EmptyGrove && !T.Trees.IsValid() && D<30500.)
        {
            Fetch(FDniproStock::EKind::Trees);
            if (!Immediate) return;
        }
        if (T.City.IsValid() && !T.Littered && D<24000.)
        {
            Fetch(FDniproStock::EKind::Litter);
            if (!Immediate) return;
        }
    }
}

// Asks for the tile's Lumen cells ahead of ShelterTile.
void ADniproDistrict::OrderShelter(FDniproTile& Tile)
{
    const auto* Names=LumenCells.Find(Tile.File);
    if (!Names || Tile.Cells) return;
    TArray<FSoftObjectPath> Paths;
    for (const auto& Name:*Names) Paths.Emplace(DniproSpace::LumenAsset(Name));
    if (!Paths.IsEmpty()) Tile.Cells=UAssetManager::GetStreamableManager().RequestAsyncLoad(MoveTemp(Paths));
}

void ADniproDistrict::PreviewBAM()
{
    const auto Data=DniproSpace::Read(TEXT("world.json"));
    if (!Data || !Load(*Data)) return;
    const auto& Start=Data->GetArrayField(TEXT("start"));
    UpdateNeighborhood(DniproSpace::Location(Start[0]->AsNumber(),Start[1]->AsNumber()),true);
}

void ADniproDistrict::ShelterTile(FDniproTile& Tile)
{
    const auto* Names=LumenCells.Find(Tile.File);
    if (!Names) return;
    for (const auto& Name:*Names)
    {
        const FString Asset=DniproSpace::LumenAsset(Name);
        // A plain load would wait for everything else that is still streaming.
        auto* Shape=FindObject<UStaticMesh>(nullptr,*Asset);
        if (!Shape) Shape=LoadObject<UStaticMesh>(nullptr,*Asset);
        if (!Shape)
        {
            UE_LOG(LogTemp,Warning,TEXT("Missing Lumen cell %s"),*Asset);
            continue;
        }
        // Never drawn and casts no shadow: the procedural city does both. It
        // still gives Lumen a distance field and surface cards, so light
        // bounces off facades and asphalt and stays out of courtyards.
        auto* Copy=NewObject<UStaticMeshComponent>(this,NAME_None,RF_Transient);
        Copy->SetMobility(EComponentMobility::Static);
        Copy->SetStaticMesh(Shape);
        Copy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Copy->SetCanEverAffectNavigation(false);
        Copy->SetGenerateOverlapEvents(false);
        Copy->SetCastShadow(false);
        // -DniproLumenShow draws the copies, to inspect them and their fields.
        Copy->SetVisibility(FParse::Param(FCommandLine::Get(),TEXT("DniproLumenShow")));
        Copy->SetAffectIndirectLightingWhileHidden(true);
        Copy->bAffectDistanceFieldLighting=true;
        const auto& Slots=Shape->GetStaticMaterials();
        for (int32 I=0;I<Slots.Num();++I) Copy->SetMaterial(I,Surface(Slots[I].MaterialSlotName.ToString()));
        Copy->RegisterComponent();
        Tile.Lumen.Add(Copy);
    }
}

void ADniproDistrict::ShadeGrove(FDniproTile& Tile)
{
    // The crowns as Lumen sees them: one hidden instance per tree on the same
    // spot, without the per-tree lean. Shade under the trees, green bounce.
    for (int32 I=0;I<4 && I<LumenPlants.Num();++I)
    {
        if (Tile.Plants[I].IsEmpty()) continue;
        const FString Asset=DniproSpace::LumenAsset(LumenPlants[I]);
        auto* Shape=LoadObject<UStaticMesh>(nullptr,*Asset);
        if (!Shape) continue;
        auto* Copy=NewObject<UInstancedStaticMeshComponent>(this,NAME_None,RF_Transient);
        Copy->SetMobility(EComponentMobility::Static);
        Copy->SetStaticMesh(Shape);
        Copy->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Copy->SetCanEverAffectNavigation(false);
        Copy->SetGenerateOverlapEvents(false);
        Copy->SetCastShadow(false);
        Copy->SetVisibility(false);
        Copy->SetAffectIndirectLightingWhileHidden(true);
        Copy->bAffectDistanceFieldLighting=true;
        const auto& Slots=Shape->GetStaticMaterials();
        for (int32 J=0;J<Slots.Num();++J) Copy->SetMaterial(J,Surface(Slots[J].MaterialSlotName.ToString()));
        Copy->RegisterComponent();
        Copy->AddInstances(Tile.Plants[I],false,true);
        Tile.LumenTrees.Add(Copy);
    }
}

#if WITH_EDITOR
namespace DniproSpace
{
// Railings, bars, lamps, painted lines and leaf decals are thinner than a
// distance-field voxel or partly transparent. In Lumen they would only
// darken the bounce around them.
static bool LeaveOut(const FString& Slug)
{
    return Slug==TEXT("dk19rail") || Slug==TEXT("dkrail") || Slug==TEXT("dklamp") ||
        Slug==TEXT("dk19bars") || Slug==TEXT("dkline") || Slug==TEXT("dkwshadow") ||
        Slug==TEXT("dksky") || Slug.StartsWith(TEXT("dkleaf"));
}

static bool SaveCell(const FString& Name,const TArray<FDniproPart>& Parts,const TArray<TArray<int32>>& Lists,
                     bool bOnlyMissing,UMaterialInterface* Placeholder,int32& Built)
{
    const FString PackageName=TEXT("/Game/Dnipro/Lumen/")+Name;
    const FString File=FPackageName::LongPackageNameToFilename(PackageName,FPackageName::GetAssetPackageExtension());
    if (bOnlyMissing && FPaths::FileExists(File)) return true;
    int32 Triangles=0;
    for (const auto& List:Lists) Triangles+=List.Num();
    FMeshDescription Mesh;
    FStaticMeshAttributes Attributes(Mesh);
    Attributes.Register();
    auto Positions=Attributes.GetVertexPositions();
    auto Normals=Attributes.GetVertexInstanceNormals();
    auto Tangents=Attributes.GetVertexInstanceTangents();
    auto Signs=Attributes.GetVertexInstanceBinormalSigns();
    auto Colors=Attributes.GetVertexInstanceColors();
    auto UVs=Attributes.GetVertexInstanceUVs();
    UVs.SetNumChannels(1);
    auto SlotNames=Attributes.GetPolygonGroupMaterialSlotNames();
    Mesh.ReserveNewVertices(Triangles*3);
    Mesh.ReserveNewVertexInstances(Triangles*3);
    Mesh.ReserveNewTriangles(Triangles);
    TArray<FName> Slots;
    for (int32 P=0;P<Parts.Num();++P)
    {
        const auto& List=Lists[P];
        if (List.IsEmpty()) continue;
        const FPolygonGroupID Group=Mesh.CreatePolygonGroup();
        Slots.Add(FName(*Parts[P].Surface));
        SlotNames[Group]=Slots.Last();
        const auto& V=Parts[P].Buffers.ProcVertexBuffer;
        const auto& Id=Parts[P].Buffers.ProcIndexBuffer;
        for (const int32 I:List)
        {
            FVertexInstanceID Corner[3];
            for (int32 K=0;K<3;++K)
            {
                const FProcMeshVertex& S=V[Id[I+K]];
                const FVertexID Point=Mesh.CreateVertex();
                Positions[Point]=FVector3f(S.Position);
                const FVertexInstanceID Instance=Mesh.CreateVertexInstance(Point);
                Normals[Instance]=FVector3f(S.Normal);
                Tangents[Instance]=FVector3f(S.Tangent.TangentX);
                Signs[Instance]=S.Tangent.bFlipTangentY?-1.f:1.f;
                // The static mesh build stores colours as sRGB bytes.
                Colors[Instance]=FVector4f(FLinearColor::FromSRGBColor(S.Color));
                UVs.Set(Instance,0,FVector2f(S.UV0));
                Corner[K]=Instance;
            }
            Mesh.CreateTriangle(Group,TArrayView<const FVertexInstanceID>(Corner,3));
        }
    }

    UPackage* Package=CreatePackage(*PackageName);
    Package->FullyLoad();
    UStaticMesh* Asset=NewObject<UStaticMesh>(Package,FName(*FPaths::GetCleanFilename(Name)),RF_Public|RF_Standalone);
    FStaticMeshSourceModel& Source=Asset->AddSourceModel();
    auto& Build=Source.BuildSettings;
    Build.bRecomputeNormals=false;
    Build.bRecomputeTangents=false;
    Build.bUseMikkTSpace=false;
    Build.bGenerateLightmapUVs=false;
    Build.bRemoveDegenerates=true;
    Build.bBuildReversedIndexBuffer=false;
    // Facades are single sheets. One voxel per 20 cm, solid both ways.
    Build.bGenerateDistanceFieldAsIfTwoSided=true;
    Build.DistanceFieldResolutionScale=.25f;
    Build.MaxLumenMeshCards=16;
    *Asset->CreateMeshDescription(0)=MoveTemp(Mesh);
    Asset->CommitMeshDescription(0);
    for (const FName& Slot:Slots) Asset->GetStaticMaterials().Add(FStaticMaterial(Placeholder,Slot,Slot));
    // One render section per surface. Without explicit section info the
    // distance field build sees no sections and stores an empty field.
    for (int32 I=0;I<Slots.Num();++I)
    {
        FMeshSectionInfo Info(I);
        Info.bCastShadow=false;
        Info.bEnableCollision=false;
        Info.bAffectDistanceFieldLighting=true;
        Asset->GetSectionInfoMap().Set(0,I,Info);
    }
    Asset->GetOriginalSectionInfoMap().CopyFrom(Asset->GetSectionInfoMap());
    Asset->Build(true);
    Asset->MarkPackageDirty();
    FSavePackageArgs Args;
    Args.TopLevelFlags=RF_Public|RF_Standalone;
    Args.SaveFlags=SAVE_NoError;
    if (!UPackage::SavePackage(Package,Asset,*File,Args))
    {
        UE_LOG(LogTemp,Error,TEXT("DNIPRO_LUMEN_FAIL save=%s"),*File);
        return false;
    }
    ++Built;
    if (Built%200==0)
    {
        UE_LOG(LogTemp,Display,TEXT("DNIPRO_LUMEN progress=%d"),Built);
        CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
    }
    return true;
}
}
#endif

int32 UDniproBake::BakeLumenProxies(bool bOnlyMissing)
{
#if WITH_EDITOR
    const auto World=DniproSpace::Read(TEXT("world.json"));
    UMaterialInterface* Placeholder=LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Base.M_Base"));
    if (!World || !Placeholder) return -1;
    TArray<FDniproTile> Tiles;
    DniproSpace::ReadTiles(*World,Tiles);
    constexpr double Cell=3500.,Half=7000.;
    constexpr int32 Side=4;
    // The first city keeps its cells in Lumen itself, the others in folders.
    const FString Folder=DniproSpace::Town().IsEmpty()?FString():DniproSpace::Town()+TEXT("/");
    const auto Index=MakeShared<FJsonObject>();
    int32 Count=0,Built=0;
    for (const auto& Tile:Tiles)
    {
        TArray<FDniproPart> Parts;
        if (!DniproSpace::Decode(Tile.File,Parts))
        {
            UE_LOG(LogTemp,Error,TEXT("DNIPRO_LUMEN_FAIL tile=%s"),*Tile.File);
            return -1;
        }
        // The same weathering as at run time, so the copy matches the city.
        for (auto& Part:Parts) DniproSpace::WeatherSurface(Part,Tile);
        TArray<TArray<TArray<int32>>> Buckets;
        Buckets.SetNum(Side*Side);
        for (auto& Bucket:Buckets) Bucket.SetNum(Parts.Num());
        for (int32 P=0;P<Parts.Num();++P)
        {
            if (DniproSpace::LeaveOut(Parts[P].Surface)) continue;
            const auto& V=Parts[P].Buffers.ProcVertexBuffer;
            const auto& Id=Parts[P].Buffers.ProcIndexBuffer;
            for (int32 I=0;I+2<Id.Num();I+=3)
            {
                const FVector Mid=(V[Id[I]].Position+V[Id[I+1]].Position+V[Id[I+2]].Position)/3.;
                const int32 X=FMath::Clamp(FMath::FloorToInt32((Mid.X-(Tile.Center.X-Half))/Cell),0,Side-1);
                const int32 Y=FMath::Clamp(FMath::FloorToInt32((Mid.Y-(Tile.Center.Y-Half))/Cell),0,Side-1);
                Buckets[X+Y*Side][P].Add(I);
            }
        }
        TArray<TSharedPtr<FJsonValue>> Names;
        const FString Stem=FPaths::GetBaseFilename(Tile.File);
        for (int32 C=0;C<Buckets.Num();++C)
        {
            int32 Triangles=0;
            for (const auto& List:Buckets[C]) Triangles+=List.Num();
            if (!Triangles) continue;
            const FString Name=Folder+FString::Printf(TEXT("L_%s_%d"),*Stem,C);
            Names.Add(MakeShared<FJsonValueString>(Name));
            ++Count;
            if (!DniproSpace::SaveCell(Name,Parts,Buckets[C],bOnlyMissing,Placeholder,Built)) return -1;
        }
        if (!Names.IsEmpty()) Index->SetArrayField(Tile.File,Names);
    }
    // The four plant prototypes, in the same order as ADniproDistrict::Load.
    TArray<TSharedPtr<FJsonValue>> Kinds;
    const TCHAR* Species[]={TEXT("tree_lush"),TEXT("poplar"),TEXT("stump"),TEXT("bush_lush")};
    for (int32 I=0;I<4;++I)
    {
        TArray<FDniproPart> Parts;
        if (!DniproSpace::Decode(FString::Printf(TEXT("Models/%s.dmesh"),Species[I]),Parts)) return -1;
        for (auto& Part:Parts) DniproSpace::CurveSprays(Part);
        const FString Name=FString::Printf(TEXT("L_plant_%s"),Species[I]);
        TArray<TArray<int32>> All;
        for (const auto& Part:Parts)
        {
            auto& List=All.AddDefaulted_GetRef();
            for (int32 J=0;J+2<Part.Buffers.ProcIndexBuffer.Num();J+=3) List.Add(J);
        }
        if (!DniproSpace::SaveCell(Name,Parts,All,bOnlyMissing,Placeholder,Built)) return -1;
        Kinds.Add(MakeShared<FJsonValueString>(Name));
    }
    const auto Root=MakeShared<FJsonObject>();
    Root->SetArrayField(TEXT("plants"),Kinds);
    Root->SetNumberField(TEXT("cell"),Cell);
    Root->SetObjectField(TEXT("tiles"),Index);
    FString Text;
    if (!FJsonSerializer::Serialize(Root,TJsonWriterFactory<>::Create(&Text)) ||
        !FFileHelper::SaveStringToFile(Text,*DniproSpace::Path(TEXT("lumen.json")),FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
        return -1;
    // Load every cell once and wait for its distance field and Lumen cards, so
    // they sit in the derived data cache before the game or the cook needs them.
    TArray<FString> All;
    for (const auto& Item:Index->Values) for (const auto& Name:Item.Value->AsArray()) All.Add(Name->AsString());
    for (const auto& Name:Kinds) All.Add(Name->AsString());
    TArray<UStaticMesh*> Batch;
    for (int32 I=0;I<All.Num();++I)
    {
        const FString Asset=DniproSpace::LumenAsset(All[I]);
        if (auto* Shape=LoadObject<UStaticMesh>(nullptr,*Asset)) Batch.Add(Shape);
        if (Batch.Num()==256 || I+1==All.Num())
        {
            if (GDistanceFieldAsyncQueue) GDistanceFieldAsyncQueue->BlockUntilAllBuildsComplete();
            if (GCardRepresentationAsyncQueue) GCardRepresentationAsyncQueue->BlockUntilAllBuildsComplete();
            UE_LOG(LogTemp,Display,TEXT("DNIPRO_LUMEN fields=%d/%d"),I+1,All.Num());
            Batch.Reset();
            CollectGarbage(GARBAGE_COLLECTION_KEEPFLAGS);
        }
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_LUMEN cells=%d built=%d"),Count,Built);
    return Count;
#else
    return -1;
#endif
}
