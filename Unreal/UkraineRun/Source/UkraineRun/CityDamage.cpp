#include "DniproPawn.h"
#include "DniproDistrict.h"
#include "ArcadeFX.h"
#include "CityAudio.h"
#include "StreetRadio.h"
#include "Components/BoxComponent.h"
#include "Dom/JsonObject.h"
#include "Materials/MaterialInstanceDynamic.h"

namespace DniproDamage
{
using FFace=TArray<FProcMeshVertex,TInlineAllocator<24>>;
struct FMark
{
    FVector At,Normal,Side,Up;
    double R;
    // The same irregular bevel is used by adjacent sections and by reloaded tiles.
    TArray<FVector,TInlineAllocator<16>> Planes;
    void Shape()
    {
        Planes.Reset();
        for (int I=0;I<12;++I)
        {
            double Angle=I*UE_PI/6.;
            Planes.Add((Side*std::cos(Angle)+Up*std::sin(Angle)*1.14)/(R*(.94+.078*std::sin(Angle*5.+At.Z))));
        }
        Planes.Add(Normal/(R*.61));
        Planes.Add(-Normal/(R*.61));
    }
};
struct FTileEdits
{
    TWeakObjectPtr<UProceduralMeshComponent> Current;
    TMap<int32,FProcMeshSection> Clean;
};
struct FFurniture
{
    FVector2D At;
    double Axis,Length,Width;
    int32 First,End;
    bool Broken=false;
};

static bool Trace(const FProcMeshSection& S,FVector Origin,FVector Dir,double& Limit,FVector& Normal)
{
    if (S.ProcIndexBuffer.IsEmpty() || S.SectionLocalBox.Max.Z<62. ||
        !FMath::LineBoxIntersection(S.SectionLocalBox.ExpandBy(.02),Origin,Origin+Dir*Limit,Dir*Limit)) return false;
    bool Found=false;
    const auto& P=S.ProcVertexBuffer;
    const auto& Id=S.ProcIndexBuffer;
    for (int I=0;I+2<Id.Num();I+=3)
    {
        const FVector A=P[Id[I]].Position,B=P[Id[I+1]].Position,C=P[Id[I+2]].Position;
        if (FMath::Max3(A.Z,B.Z,C.Z)<62.) continue;
        const FVector U=B-A,V=C-A,H=Dir^V;
        const double Det=U|H;
        if (std::abs(Det)<.001) continue;
        const FVector D=Origin-A;
        const double Sx=(D|H)/Det;
        if (Sx<0. || Sx>1.) continue;
        const FVector Q=D^U;
        const double Sy=(Dir|Q)/Det;
        if (Sy<0. || Sx+Sy>1.) continue;
        const double T=(V|Q)/Det;
        if (T<1. || T>=Limit || Origin.Z+T*Dir.Z<25.) continue;
        const FVector N=(V^U).GetSafeNormal();
        if (FMath::Abs(N.Z)>.76 && Origin.Z+T*Dir.Z<215.) continue;
        Limit=T;
        Normal=(N|Dir)>0.?-N:N;
        Found=true;
    }
    return Found;
}

static void Tri(FProcMeshSection& B,const FProcMeshVertex& A,const FProcMeshVertex& C,const FProcMeshVertex& D)
{
    const int32 N=B.ProcVertexBuffer.Num();
    B.ProcVertexBuffer.Add(A); B.ProcVertexBuffer.Add(C); B.ProcVertexBuffer.Add(D);
    B.ProcIndexBuffer.Add(N); B.ProcIndexBuffer.Add(N+1); B.ProcIndexBuffer.Add(N+2);
}
static void Fan(FProcMeshSection& B,const FFace& F)
{
    for (int32 K=2;K<F.Num();++K) Tri(B,F[0],F[K-1],F[K]);
}
static FProcMeshVertex Between(const FProcMeshVertex& A,const FProcMeshVertex& B,double T)
{
    FProcMeshVertex C=A;
    C.Position=FMath::Lerp(A.Position,B.Position,T);
    C.UV0=FMath::Lerp(A.UV0,B.UV0,T);
    C.Normal=FMath::Lerp(A.Normal,B.Normal,T).GetSafeNormal();
    return C;
}

// Split an arbitrary original triangle against the convex boundary. Carry its
// UVs through each split. Interior polygons become recessed, shaded masonry.
static bool Cut(FProcMeshSection& Section,const FMark& M)
{
    const double Radius=M.R*1.64;
    if (Section.SectionLocalBox.Max.Z<62. || !Section.SectionLocalBox.ExpandBy(Radius).IsInside(M.At)) return false;
    const FVector Pad(Radius);
    const FBox Box(M.At-Pad,M.At+Pad);
    const auto& P=Section.ProcVertexBuffer;
    const auto& Id=Section.ProcIndexBuffer;
    FProcMeshSection Result;
    Result.SectionLocalBox=Section.SectionLocalBox;
    int32 Last=0;
    auto Copy=[&](int32 End) {
        for (;Last<End;++Last)
        {
            Result.ProcIndexBuffer.Add(Result.ProcVertexBuffer.Num());
            Result.ProcVertexBuffer.Add(P[Id[Last]]);
        }
    };
    for (int32 I=0;I+2<Id.Num();I+=3)
    {
        const auto& A=P[Id[I]];
        const auto& B=P[Id[I+1]];
        const auto& C=P[Id[I+2]];
        if (FMath::Max3(A.Position.Z,B.Position.Z,C.Position.Z)<26.) continue;
        const FVector Low=A.Position.ComponentMin(B.Position).ComponentMin(C.Position);
        const FVector High=A.Position.ComponentMax(B.Position).ComponentMax(C.Position);
        if (!FBox(Low,High).Intersect(Box) ||
            (FMath::ClosestPointOnTriangleToPoint(M.At,A.Position,B.Position,C.Position)-M.At).SizeSquared()>Radius*Radius) continue;
        FFace Work{A,B,C},Keep,Off;
        TArray<FProcMeshVertex,TInlineAllocator<80>> Outside;
        for (const auto& N:M.Planes)
        {
            Keep.Reset(); Off.Reset();
            const FProcMeshVertex* Prev=&Work.Last();
            double D=((Prev->Position-M.At)|N)-1.;
            for (const auto& V:Work)
            {
                const double E=((V.Position-M.At)|N)-1.;
                if ((E>0)!=(D>0))
                {
                    auto Edge=Between(*Prev,V,D/(D-E));
                    Off.Add(Edge); Keep.Add(Edge);
                }
                (E>0?Off:Keep).Add(V);
                D=E; Prev=&V;
            }
            if (Keep.Num()<3) { Work.Reset(); break; }
            for (int J=2;J<Off.Num();++J)
            {
                Outside.Add(Off[0]); Outside.Add(Off[J-1]); Outside.Add(Off[J]);
            }
            Work=Keep;
        }
        if (Work.Num()<3) continue;
        Copy(I);
        Last=I+3;
        for (auto V:Outside)
        {
            const double T=(V.Position-M.At).Size()/M.R;
            if (T<1.28)
            {
                const float S=float(FMath::Clamp(.37+1.55*(T-.93),.23,1.));
                V.Color=FColor(uint8(V.Color.R*S),uint8(V.Color.G*S),uint8(V.Color.B*S),255);
            }
            Result.ProcIndexBuffer.Add(Result.ProcVertexBuffer.Num());
            Result.ProcVertexBuffer.Add(V);
        }
        FFace Inner;
        for (auto V:Work)
        {
            const double Noise=std::sin(V.Position.X*.063+V.Position.Z*.17+V.Position.Y*.14);
            V.Position-=M.Normal*(M.R*(.43+.085*Noise));
            V.Color=FColor(12,10,9,255);
            Result.SectionLocalBox+=V.Position;
            Inner.Add(V);
        }
        Fan(Result,Inner);
        for (int J=0;J<Work.Num();++J)
        {
            int K=(J+1)%Work.Num();
            bool Edge=false;
            for (const auto& N:M.Planes)
            {
                if (FMath::Abs(((Work[J].Position-M.At)|N)-1.)<.0001 &&
                    FMath::Abs(((Work[K].Position-M.At)|N)-1.)<.0001) { Edge=true; break; }
            }
            if (!Edge) continue;
            auto V=Work[J],W=Work[K],X=Inner[K],Y=Inner[J];
            V.Normal=W.Normal=X.Normal=Y.Normal=((W.Position-V.Position)^M.Normal).GetSafeNormal();
            const int32 Div=FMath::Clamp(FMath::CeilToInt((V.Position-W.Position).Size()/15.),1,24);
            auto Broken=[&](int32 ID,double U) {
                auto Surface=Between(V,W,U),InnerWall=Between(Y,X,U);
                double Noise=std::sin(Surface.Position.X*.18+Surface.Position.Y*.17+Surface.Position.Z*.21);
                auto Brick=Between(Surface,InnerWall,.17+.072*Noise);
                const double Depth=FMath::Min(17.,M.R*.113);
                const FVector Radial=(Surface.Position-M.At).GetSafeNormal();
                Brick.Position-=Radial*(Depth*(.85+.42*Noise));
                Brick.Color=FColor(156,92,58,255);
                Surface.Color=FColor(209,191,164,255);
                auto Back=Between(Surface,InnerWall,.52);
                Back.Position-=Radial*(Depth*(.67-.17*Noise));
                Back.Color=FColor(56,43,34,255);
                Brick.UV0.Y+=.07; Back.UV0.Y+=.31; InnerWall.UV0.Y+=.49;
                return ID==0?Surface:ID==1?Brick:ID==2?Back:InnerWall;
            };
            for (int32 L=0;L<Div;++L) for (int32 Layer=0;Layer<3;++Layer)
            {
                const double U=double(L)/Div,U1=double(L+1)/Div;
                auto P0=Broken(Layer,U),P1=Broken(Layer,U1);
                auto P2=Broken(Layer+1,U1),P3=Broken(Layer+1,U);
                Tri(Result,P0,P1,P2); Tri(Result,P0,P2,P3);
            }
        }
    }
    if (Last==0) return false;
    Copy(Id.Num());
    Section=MoveTemp(Result);
    return true;
}

static void Rebuild(FTileEdits& Tile,UProceduralMeshComponent* Mesh,const TArray<FMark>& Marks)
{
    if (Tile.Current.Get()!=Mesh) { Tile.Current=Mesh; Tile.Clean.Reset(); }
    for (int I=0;I<Mesh->GetNumSections();++I)
    {
        const auto* Clean=Tile.Clean.Find(I);
        const FProcMeshSection& Initial=Clean?*Clean:*Mesh->GetProcMeshSection(I);
        if (!Clean && !Marks.ContainsByPredicate([&](const FMark& M){
            return Initial.SectionLocalBox.ExpandBy(M.R*1.65).IsInside(M.At); })) continue;
        FProcMeshSection Work=Initial;
        bool Changed=false;
        for (const auto& M:Marks) Changed|=Cut(Work,M);
        if (!Changed && !Clean) continue;
        if (!Clean) Tile.Clean.Add(I,Initial);
        Mesh->SetProcMeshSection(I,Work);
    }
}

// Individual stone chips have their own closed convex bodies. Only local
// coordinates go to Chaos so meshes remain stable near the edge of the map.
static UProceduralMeshComponent* Shard(ADniproDistrict* World,UMaterialInterface* Material,
                                      FVector Where,FVector Axis,double Size,FRandomStream& R)
{
    auto* Mesh=NewObject<UProceduralMeshComponent>(World,NAME_None,RF_Transient);
    Mesh->SetWorldLocation(Where);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->SetGenerateOverlapEvents(false);
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetCollisionObjectType(ECC_PhysicsBody);
    Mesh->SetCollisionResponseToAllChannels(ECR_Ignore);
    Mesh->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
    Mesh->SetCollisionResponseToChannel(ECC_WorldStatic,ECR_Block);
    Mesh->bUseComplexAsSimpleCollision=false;
    TArray<FVector> Hull;
    FProcMeshSection Part;
    Part.SectionLocalBox.Init();
    const double Thick=Size*R.FRandRange(.28f,.67f);
    const double Width=R.FRandRange(.58f,1.f);
    for (int I=0;I<5;++I)
    {
        const double A=I*UE_TWO_PI/5.,D=R.FRandRange(.74f,1.2f)*Size;
        FVector Point(D*std::cos(A),Width*D*std::sin(A),-Thick*.5);
        Hull.Add(Point); Hull.Add(Point+FVector(0,0,Thick));
    }
    auto Surface=[&](int A,int B,int C) {
        const FVector N=((Hull[C]-Hull[A])^(Hull[B]-Hull[A])).GetSafeNormal();
        FFace Face;
        const uint8 Tone=uint8(R.RandRange(128,245));
        for (int I:{A,B,C})
        {
            FProcMeshVertex V;
            V.Position=Hull[I]; V.Normal=N;
            V.Tangent=FProcMeshTangent((Hull[B]-Hull[A]).GetSafeNormal(),false);
            V.UV0=FVector2D(V.Position.X+V.Position.Z*.6,V.Position.Y+V.Position.Z*.82)/56.;
            V.Color=FColor(Tone,uint8(Tone*.88),uint8(Tone*.75),255);
            Part.SectionLocalBox+=V.Position;
            Face.Add(V);
        }
        Fan(Part,Face);
    };
    for (int I=0;I<10;I+=2)
    {
        int J=(I+2)%10;
        Surface(I,I+1,J); Surface(J,I+1,J+1);
        if (I>0 && J!=0) { Surface(0,I,J); Surface(1,J+1,I+1); }
    }
    Mesh->SetMaterial(0,Material);
    Mesh->SetProcMeshSection(0,Part);
    Mesh->AddCollisionConvexMesh(Hull);
    Mesh->SetLinearDamping(.3f); Mesh->SetAngularDamping(.52f);
    Mesh->RegisterComponent();
    Mesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    Mesh->SetSimulatePhysics(true);
    Mesh->SetPhysicsLinearVelocity(Axis*R.FRandRange(100.f,370.f)+R.VRand()*127.+FVector(0,0,101));
    Mesh->SetPhysicsAngularVelocityInDegrees(R.VRand()*R.FRandRange(182.f,542.f));
    return Mesh;
}
}

struct FDistrictDamage
{
    TArray<FSetPiece> Bodies;
    TArray<DniproDamage::FFurniture> Props;
    TArray<DniproDamage::FMark> Marks;
    TMap<int32,DniproDamage::FTileEdits> Edits;
    TArray<TWeakObjectPtr<UProceduralMeshComponent>> Chunks;
    float Delay=0;
};


bool ADniproPawn::LoadDamageScene()
{
    DamageScene=MakeShared<FDistrictDamage>();
    auto& D=*DamageScene;
    const FString Props=TEXT("Models/street_bodies");
    const auto Meta=DniproSpace::Read(Props+TEXT(".json"));
    if (!Meta || !City->LoadBreakables(Props,D.Bodies)) return false;
    for (auto& Row:Meta->GetArrayField(TEXT("groups")))
    {
        const auto& A=Row->AsArray();
        if (A.Num()!=7) return false;
        auto& Prop=D.Props.AddDefaulted_GetRef();
        Prop.At=FVector2D(A[0]->AsNumber(),A[1]->AsNumber());
        Prop.Axis=A[2]->AsNumber();
        Prop.Length=A[3]->AsNumber(); Prop.Width=A[4]->AsNumber();
        Prop.First=int32(A[5]->AsNumber()); Prop.End=int32(A[6]->AsNumber());
        if (Prop.First<0 || Prop.End<=Prop.First || Prop.End>D.Bodies.Num()) return false;
    }
    for (auto& B:D.Bodies) { B.Mesh->SetVisibility(true); B.Mesh->SetCullDistance(13500.f); }
    auto* Ground=NewObject<UBoxComponent>(City,NAME_None,RF_Transient);
    // Covers the whole map, a metre past its edges.
    const auto& Town=State.Town;
    Ground->SetWorldLocation(DniproSpace::Location((Town.MinX+Town.MaxX)*.5,(Town.MinY+Town.MaxY)*.5,-.43));
    const double Half=FMath::Max(Town.MaxX-Town.MinX,Town.MaxY-Town.MinY)*50.+100.;
    Ground->InitBoxExtent(FVector(Half,Half,50));
    Ground->SetCanEverAffectNavigation(false);
    Ground->SetGenerateOverlapEvents(false);
    Ground->SetCollisionObjectType(ECC_WorldStatic);
    Ground->SetCollisionResponseToAllChannels(ECR_Ignore);
    Ground->SetCollisionResponseToChannel(ECC_PhysicsBody,ECR_Block);
    Ground->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
    Ground->RegisterComponent();
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_PROPS groups=%d bodies=%d"),D.Props.Num(),D.Bodies.Num());
    return true;
}

void ADniproPawn::BreakStreetProp(int32 Index,float Strength,FVector Travel)
{
    auto& D=*DamageScene;
    auto& Prop=D.Props[Index];
    if (Prop.Broken) return;
    Prop.Broken=true;
    ++State.BrokenProps;
    FRandomStream R(Index*761+121);
    const FVector Origin=DniproSpace::Location(Prop.At.X,Prop.At.Y,.37);
    for (int I=Prop.First;I<Prop.End;++I)
    {
        auto& Body=D.Bodies[I];
        auto* Mesh=Body.Mesh;
        Mesh->SetCollisionEnabled(ECollisionEnabled::PhysicsOnly);
        Mesh->SetSimulatePhysics(true);
        FVector Apart=(Body.Pivot-Origin).GetSafeNormal2D();
        const auto Kick=Travel.GetSafeNormal2D()*R.FRandRange(110.f,290.f)+
             Apart*95.+FVector(0.,0.,R.FRandRange(87.f,235.f));
        Mesh->SetPhysicsLinearVelocity(Kick*(.37+Strength*1.75));
        Mesh->SetPhysicsAngularVelocityInDegrees(R.VRand()*(143.+383.*Strength));
        Body.Released=true;
        Body.Sounded=false;
        Body.PreviousDown=0;
    }
    Effects->RubbleImpact(Origin,Strength);
    CityAudio->DebrisAudio(Origin,Strength);
    Shake=FMath::Max(Shake,.19*Strength);
}

void ADniproPawn::DriveGame(double Dt,Dnipro::Input Keys)
{
    auto& S=State.Sim;
    const FVector2D From(S.x,S.y);
    const double InitialSpeed=S.speed;
    // Earth, sand and wet grass hold the tyres worse than asphalt.
    if (Active>=0) S.grip=1.-(Active?.42:.3)*Terrain(From);
    const float Impact=DriveWithDamage(Dt,Keys);
    if (Active<0) return;
    auto& Car=Vehicles[Active];
    if (Impact>0)
    {
        CityAudio->Crash(Car.Contact,Impact);
        if (Impact>.25f) Effects->Flicker(Car.Contact,FVector::UpVector,1.24f);
        if (Car.WallHit && !State.Studio && Impact>.08f)
        {
            const auto Start=DniproSpace::Location(S.x,S.y,.83);
            auto D=Car.Contact-Start;
            D.Z=0;
            DamageSurface(Start,D.GetSafeNormal(),21.f+112.f*Impact,float(D.Size()+108.));
        }
    }
    if (State.Studio || FMath::Abs(InitialSpeed)<1.35) return;
    const FVector2D Move=FVector2D(S.x,S.y)-From;
    const FVector2D Axis(std::sin(S.yaw),std::cos(S.yaw));
    const int Steps=FMath::CeilToInt(Move.Size()/.42)+1;
    for (int I=0;I<DamageScene->Props.Num();++I)
    {
        const auto& P=DamageScene->Props[I];
        if (P.Broken || (P.At-From).SizeSquared()>144.) continue;
        bool Overlap=false;
        for (int J=0;J<Steps && !Overlap;++J)
        {
            const auto Center=From+Move*(double(J+1)/Steps);
            const double Reach=(Car.Length-Car.Width)*.5;
            for (int K=-2;K<=2;++K)
            {
                auto Sample=Center+Axis*(K*Reach*.5);
                if (Dnipro::RoadRules::touches(Sample.X,Sample.Y,Car.Width*.5,
                        P.At.X,P.At.Y,P.Axis,P.Width,P.Length)) { Overlap=true; break; }
            }
        }
        if (!Overlap) continue;
        const float Force=float(FMath::Clamp(FMath::Abs(InitialSpeed)*.05,.16,1.));
        BreakStreetProp(I,Force,FVector(Axis.Y,Axis.X,0.)*FMath::Sign(InitialSpeed));
        S.speed*=Active>0?.92:.73;
        if (Active>0) Car.PitchRate-=12.*Force;
    }
}

void ADniproPawn::TickDamageScene(double Dt)
{
    auto& D=*DamageScene;
    D.Delay=FMath::Max(0.f,D.Delay-float(Dt));
    State.Feedback=FMath::Max(0.f,State.Feedback-float(Dt));
    if (!State.Studio) Shake=FMath::Max(0.,Shake-2.6*Dt);
    for (auto& Item:D.Edits)
    {
        auto* Mesh=City->Tiles[Item.Key].City.Get();
        if (Mesh && Mesh!=Item.Value.Current.Get()) DniproDamage::Rebuild(Item.Value,Mesh,D.Marks);
        if (!Mesh) Item.Value.Clean.Reset();
    }
    if (!State.BrokenProps) return;
    for (auto& B:D.Bodies)
    {
        if (!B.Released || B.Sounded) continue;
        const double Z=B.Mesh->GetPhysicsLinearVelocity().Z;
        if (B.PreviousDown<-93. && Z>B.PreviousDown*.27)
        {
            B.Sounded=true;
            auto P=B.Mesh->GetComponentLocation();
            P.Z=11.;
            Effects->RubbleImpact(P,.33f);
            CityAudio->DebrisAudio(P,.38f);
        }
        B.PreviousDown=Z;
    }
}

void ADniproPawn::ResetDamageScene()
{
    if (!DamageScene) return;
    auto& D=*DamageScene;
    for (auto& Prop:D.Props) Prop.Broken=false;
    for (auto& B:D.Bodies)
    {
        if (!B.Released) continue;
        B.Mesh->SetSimulatePhysics(false);
        B.Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        B.Mesh->SetWorldLocationAndRotation(B.Pivot,FQuat::Identity,false,nullptr,ETeleportType::ResetPhysics);
        B.Released=false;
    }
    for (auto& Item:D.Edits)
        if (auto* Mesh=Item.Value.Current.Get())
            for (const auto& S:Item.Value.Clean) Mesh->SetProcMeshSection(S.Key,S.Value);
    D.Edits.Reset(); D.Marks.Reset();
    for (auto& C:D.Chunks) if (C.IsValid()) C->DestroyComponent();
    D.Chunks.Reset();
    State.BrokenProps=State.WallMarks=0;
    State.Feedback=D.Delay=0;
    Shake=0;
    Effects->ResetSetEffects();
}

bool ADniproPawn::DamageSurface(FVector Eye,FVector View,float Size,float Range,FVector* HitAt,FVector* HitNormal)
{
    auto& D=*DamageScene;
    FVector Normal=FVector::ZeroVector;
    double Distance=Range;
    for (int I=0;I<City->Tiles.Num();++I)
    {
        const auto& Tile=City->Tiles[I];
        auto* Mesh=Tile.City.Get();
        if (!Mesh || (Tile.Center-FVector2D(Eye.X,Eye.Y)).Size()>Distance+10300.) continue;
        const auto* Edit=D.Edits.Find(I);
        for (int J=0;J<Mesh->GetNumSections();++J)
        {
            const auto* S=Edit && Edit->Current.Get()==Mesh?Edit->Clean.Find(J):nullptr;
            DniproDamage::Trace(S?*S:*Mesh->GetProcMeshSection(J),Eye,View,Distance,Normal);
        }
    }
    if (Normal.IsNearlyZero()) return false;
    const FVector At=Eye+View*Distance;
    if (HitAt) *HitAt=At;
    if (HitNormal) *HitNormal=Normal;
    const bool Big=Size>160.f;
    auto* Mark=D.Marks.FindByPredicate([&](const auto& M){
        return (At-M.At).Size()<M.R*.88 && (Normal|M.Normal)>.74;});
    bool RefreshAll=false;
    if (!Mark)
    {
        if (D.Marks.Num()>=48) { D.Marks.RemoveAt(0); RefreshAll=true; }
        Mark=&D.Marks.AddDefaulted_GetRef();
        Mark->At=At; Mark->Normal=Normal; Mark->R=Size;
        Mark->Side=FVector::CrossProduct(Normal,FMath::Abs(Normal.Z)<.95?FVector::UpVector:FVector::RightVector).GetSafeNormal();
        Mark->Up=FVector::CrossProduct(Normal,Mark->Side);
    }
    else Mark->R=FMath::Min(610.,Mark->R*.98+Size*.77);
    Mark->Shape();
    State.WallMarks=D.Marks.Num();
    for (int I=0;I<City->Tiles.Num();++I)
    {
        auto& Tile=City->Tiles[I];
        if (!Tile.City.IsValid()) continue;
        const FVector2D Offset=Tile.Center-FVector2D(Mark->At.X,Mark->At.Y);
        if (FMath::Max(FMath::Abs(Offset.X),FMath::Abs(Offset.Y))>7010.+Mark->R*1.64 &&
            !(RefreshAll && D.Edits.Contains(I))) continue;
        DniproDamage::Rebuild(D.Edits.FindOrAdd(I),Tile.City.Get(),D.Marks);
        if (D.Edits[I].Clean.IsEmpty()) D.Edits.Remove(I);
    }
    FRandomStream Rand(int(At.X+At.Z*7+Mark->R));
    for (int I=0;I<(Big?24:Size>45.f?10:4);++I)
    {
        const double S=FMath::Clamp(double(Size)*Rand.FRandRange(.033f,.117f),2.5,35.);
        const double Angle=I*2.39996;
        auto Where=At+Normal*(S+6.)+(Mark->Side*std::sin(Angle)+Mark->Up*std::cos(Angle))*(Size*.69*std::sqrt(Rand.FRand()));
        Where.Z=FMath::Max(Where.Z,S+10.);
        auto* Fragment=DniproDamage::Shard(City,City->Surface(I%3?TEXT("dkraw"):TEXT("dkbrick")),Where,Normal,S,Rand);
        D.Chunks.Add(Fragment);
        if (D.Chunks.Num()>128)
        {
            if (D.Chunks[0].IsValid()) D.Chunks[0]->DestroyComponent();
            D.Chunks.RemoveAt(0);
        }
    }
    if (Big)
    {
        Radio->Duck();
        CityAudio->CollapseAudio(At,.91f);
        Effects->Burst(At,1.06f);
        Effects->BreakGlass(At,105.f,Normal);
    }
    else
    {
        Effects->Flicker(At,Normal,1.f);
        CityAudio->DebrisAudio(At,.63f);
    }
    Effects->RubbleImpact(At+Normal*7.,Big?1.f:.36f);
    State.Feedback=.17f;
    Shake=FMath::Max(Shake,Big?.62:.105);
    return true;
}

bool ADniproPawn::SceneEffect(bool Large)
{
    if (DamageScene->Delay>0.f) return false;
    DamageScene->Delay=Large?.41f:.127f;
    const auto& C=CameraPose;
    const auto Eye=DniproSpace::Location(C.x,C.y,C.height);
    const double Pitch=C.pitch-(!C.hide && State.Sim.mode==0?FMath::DegreesToRadians(Active>0?1.1:2.5):0.);
    const FVector Dir=FRotator(FMath::RadiansToDegrees(Pitch),FMath::RadiansToDegrees(C.yaw),0).Vector();
    if (!Large)
    {
        CityAudio->ScreenPop();
        Shake=FMath::Max(Shake,.10);
        if (DamageSurface(Eye,Dir,27.f,9700.f)) return true;
        if (Dir.Z<-.02 && Eye.Z/-Dir.Z<6600.) Effects->RubbleImpact(Eye+Dir*((Eye.Z-13.)/-Dir.Z),.17f);
        return false;
    }
    for (const double Raise:{0.,.18,.35,.52})
    {
        const FVector View=(Dir+FVector(0,0,Raise)).GetSafeNormal();
        if (DamageSurface(Eye,View,246.f,9100.f)) return true;
    }
    Notify(TEXT("K   Поверни камеру до фасаду"),1.6f);
    return false;
}

bool ADniproPawn::InspectDamage(double Radius,int32 MinDebris) const
{
    const auto& D=*DamageScene;
    if (D.Marks.IsEmpty() || D.Chunks.Num()<MinDebris || D.Marks.Last().R<Radius) return false;
    for (const auto& Chunk:D.Chunks)
        if (!Chunk.IsValid() || Chunk->GetComponentLocation().ContainsNaN() ||
            Chunk->GetComponentLocation().Z<-1.) return false;
    for (const auto& T:D.Edits)
        if (auto* Mesh=T.Value.Current.Get()) for (const auto& B:T.Value.Clean)
        {
            auto* Section=Mesh->GetProcMeshSection(B.Key);
            if (Section && Section->ProcIndexBuffer.Num()>B.Value.ProcIndexBuffer.Num()) return true;
        }
    return false;
}
