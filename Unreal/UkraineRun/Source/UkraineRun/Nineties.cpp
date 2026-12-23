// Street dressing of the nineties: dust, gravel and litter in the gutters,
// rubble along the walls, bare trampled earth and container sites by the
// blocks. Everything is a cosmetic batch per road tile, built once when the
// tile comes within 240 m and dropped again beyond 300 m.
#include "DniproDistrict.h"

#include "Dom/JsonObject.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"
#include "Misc/ScopeExit.h"
#include <cmath>

namespace Nineties
{
// The district building litter right now, so the generators can hand some
// spots to scanned meshes.
static ADniproDistrict* Scanner=nullptr;
static bool Scan(const TCHAR* Kind,const FVector& At,double Yaw,FRandomStream& R,double Scale=1.,bool Always=false)
{
    return Scanner && Scanner->PlaceScan(FName(Kind),At,Yaw,R,Scale,Always);
}
constexpr double TileHalf=7000.,Cell=50.;
constexpr int32 Side=280;

static FColor Paint(uint32 C,float Shade=1.f)
{
    const FLinearColor L=FLinearColor::FromSRGBColor(FColor(uint8(C>>16),uint8(C>>8),uint8(C),255));
    return (L*Shade).ToFColor(false);
}

// Flat-shaded triangle soup with world-space UVs (2 m repeat), so the same
// batch can carry the scanned earth material on its second section.
struct FOut
{
    FProcMeshSection& S;
    explicit FOut(FProcMeshSection& In):S(In) {}
    void Tri(const FVector& A,const FVector& B,const FVector& C,FColor Color)
    {
        const FVector N=FVector::CrossProduct(C-A,B-A).GetSafeNormal(1.e-12,FVector::UpVector);
        const FVector T=(B-A).GetSafeNormal(1.e-12,FVector::ForwardVector);
        // UV0 is uploaded as half floats: far from the origin whole repeats have
        // to go, or the texture breaks up into stripes.
        const FVector2D Whole(FMath::RoundToDouble((A.X+B.X+C.X)/600.),FMath::RoundToDouble((A.Y+B.Y+C.Y)/600.));
        for (const FVector* P:{&A,&B,&C})
        {
            FProcMeshVertex V;
            V.Position=*P;
            V.Normal=N;
            V.Tangent=FProcMeshTangent(T,false);
            V.Color=Color;
            V.UV0=FVector2D(P->X/200.,P->Y/200.)-Whole;
            S.ProcIndexBuffer.Add(S.ProcVertexBuffer.Num());
            S.ProcVertexBuffer.Add(V);
            S.SectionLocalBox+=*P;
        }
    }
    void Quad(const FVector& A,const FVector& B,const FVector& C,const FVector& D,FColor Color)
    {
        Tri(A,B,C,Color);
        Tri(A,C,D,Color);
    }
};

static FVector Turn(const FVector& V,double Yaw)
{
    const double C=std::cos(Yaw),S=std::sin(Yaw);
    return FVector(V.X*C-V.Y*S,V.X*S+V.Y*C,V.Z);
}

static void Box(FOut& O,const FVector& Base,const FVector& Half,double Yaw,FColor Color,double Lean=0.)
{
    FVector P[8];
    for (int32 I=0;I<8;++I)
    {
        FVector L((I&1)?Half.X:-Half.X,(I&2)?Half.Y:-Half.Y,(I&4)?2.*Half.Z:0.);
        L.X+=Lean*L.Z;
        P[I]=Base+Turn(L,Yaw);
    }
    const FColor Dark=FColor(uint8(Color.R*.78),uint8(Color.G*.78),uint8(Color.B*.78),255);
    O.Quad(P[4],P[5],P[7],P[6],Color);
    O.Quad(P[0],P[1],P[5],P[4],Dark);
    O.Quad(P[1],P[3],P[7],P[5],Dark);
    O.Quad(P[3],P[2],P[6],P[7],Dark);
    O.Quad(P[2],P[0],P[4],P[6],Dark);
}

// A lump: an octahedron pushed in and out, for stones, bags and heaps.
static void Lump(FOut& O,const FVector& Center,const FVector& Radius,FRandomStream& R,FColor Color,int32 Detail=1)
{
    TArray<FVector> V={{1,0,0},{-1,0,0},{0,1,0},{0,-1,0},{0,0,1},{0,0,-1}};
    TArray<FIntVector> F={{0,2,4},{2,1,4},{1,3,4},{3,0,4},{2,0,5},{1,2,5},{3,1,5},{0,3,5}};
    // Heaps and bags a hand-span or more across get a finer, rounder mesh.
    const double Span=FMath::Max(Radius.X,Radius.Y);
    const bool Big=Span>=16.;
    Detail=FMath::Max(Detail,Span>=60.?3:Big?2:Detail);
    for (int32 L=0;L<Detail;++L)
    {
        TArray<FIntVector> Next;
        TMap<uint64,int32> Mid;
        auto Split=[&](int32 A,int32 B){
            const uint64 Key=(uint64(FMath::Min(A,B))<<32)|uint64(FMath::Max(A,B));
            if (const int32* Found=Mid.Find(Key)) return *Found;
            return Mid.Add(Key,V.Add((V[A]+V[B]).GetSafeNormal()));
        };
        for (const auto& T:F)
        {
            const int32 A=Split(T.X,T.Y),B=Split(T.Y,T.Z),C=Split(T.Z,T.X);
            Next.Append({{T.X,A,C},{A,T.Y,B},{C,B,T.Z},{A,B,C}});
        }
        F=MoveTemp(Next);
    }
    if (Big)
    {
        // Lumpy but continuous: a few low waves plus a little jitter.
        const double A1=R.FRandRange(0.f,6.28f),A2=R.FRandRange(0.f,6.28f),A3=R.FRandRange(0.f,6.28f);
        for (auto& P:V)
            P*=1.+.16*std::sin(3.1*P.X+A1)*std::cos(2.3*P.Y+A2)+.09*std::sin(5.3*P.Z+4.1*P.X+A3)+R.FRandRange(-.05f,.05f);
    }
    else
        for (auto& P:V) P*=R.FRandRange(.72f,1.18f);
    for (const auto& T:F)
    {
        auto At=[&](int32 I){
            FVector P=V[I]*Radius;
            P.Z=FMath::Max(P.Z,-Radius.Z*.25);
            return Center+P;
        };
        const float Shade=Big?R.FRandRange(.93f,1.04f):R.FRandRange(.86f,1.08f);
        O.Tri(At(T.X),At(T.Z),At(T.Y),FColor(uint8(FMath::Min(255.f,Color.R*Shade)),
              uint8(FMath::Min(255.f,Color.G*Shade)),uint8(FMath::Min(255.f,Color.B*Shade)),255));
    }
}

static void Cylinder(FOut& O,const FVector& A,const FVector& B,double Ra,double Rb,int32 Segs,FColor Wall,FColor Cap)
{
    const FVector Axis=(B-A).GetSafeNormal();
    const FVector U=FVector::CrossProduct(Axis,FMath::Abs(Axis.Z)<.9?FVector::UpVector:FVector::ForwardVector).GetSafeNormal();
    const FVector W=FVector::CrossProduct(Axis,U);
    for (int32 I=0;I<Segs;++I)
    {
        const double T0=2.*PI*I/Segs,T1=2.*PI*(I+1)/Segs;
        const FVector D0=U*std::cos(T0)+W*std::sin(T0),D1=U*std::cos(T1)+W*std::sin(T1);
        O.Quad(A+D0*Ra,A+D1*Ra,B+D1*Rb,B+D0*Rb,Wall);
        if (Rb>.2) O.Tri(B,B+D0*Rb,B+D1*Rb,Cap);
    }
}

static void Bottle(FOut& O,const FVector& At,double Yaw,bool Lying,FRandomStream& R)
{
    static const uint32 Glass[]={0x2f4a2a,0x4a2c14,0x8a9a8c,0x263f26};
    const FColor C=Paint(Glass[R.RandRange(0,3)]);
    const FVector Dir=Lying?FVector(std::cos(Yaw),std::sin(Yaw),0.):FVector::UpVector;
    const FVector Base=At+(Lying?FVector(0,0,3.6):FVector::ZeroVector);
    Cylinder(O,Base,Base+Dir*19.,3.6,3.6,12,C,C);
    Cylinder(O,Base+Dir*19.,Base+Dir*21.5,3.6,2.6,12,C,C);
    Cylinder(O,Base+Dir*21.5,Base+Dir*24.,2.6,1.3,12,C,C);
    Cylinder(O,Base+Dir*24.,Base+Dir*29.,1.3,1.3,8,C,Paint(0x8a7a3a));
}

static void Litter1(FOut& O,FOut& Dirt,const FVector& At,int32 Kind,FRandomStream& R)
{
    const double Yaw=R.FRandRange(0.f,6.28f);
    switch (Kind)
    {
    case 0: // gravel and broken asphalt
        for (int32 I=R.RandRange(1,4);I>0;--I)
        {
            const FVector P=At+FVector(R.FRandRange(-14.f,14.f),R.FRandRange(-14.f,14.f),0.);
            const double S=R.FRandRange(1.2f,4.2f);
            Lump(O,P+FVector(0,0,S*.35),FVector(S,S*R.FRandRange(.6f,1.f),S*.55),R,
                 Paint(R.FRand()<.5f?0x8d8a84:0x5f5c58),0);
        }
        break;
    case 1: // cigarette butts
        for (int32 I=R.RandRange(1,3);I>0;--I)
        {
            const FVector P=At+FVector(R.FRandRange(-10.f,10.f),R.FRandRange(-10.f,10.f),.5);
            const FVector D(std::cos(Yaw+I),std::sin(Yaw+I),0.);
            Cylinder(O,P,P+D*2.4,.45,.45,4,Paint(0xc9873c),Paint(0xc9873c));
            Cylinder(O,P+D*2.4,P+D*4.,.45,.45,4,Paint(0xd8d2c4),Paint(0x3a3430));
        }
        break;
    case 2: // sunflower seed husks
        for (int32 I=R.RandRange(8,22);I>0;--I)
        {
            const FVector P=At+FVector(R.FRandRange(-16.f,16.f),R.FRandRange(-16.f,16.f),.3);
            const double A=R.FRandRange(0.f,6.28f);
            const FVector F(std::cos(A),std::sin(A),0.),S(-F.Y,F.X,0.);
            O.Tri(P-F*.6-S*.25,P+F*.6,P-F*.6+S*.25,Paint(R.FRand()<.7f?0x1c1a1a:0x4a4642));
        }
        break;
    case 3: // paper, a cigarette packet, a bus ticket
    {
        // A scanned piece whenever we have one: the flat card looked like a sticker.
        if (Scan(TEXT("paper"),At,Yaw,R,1.,true)) break;
        const FColor C=Paint(R.FRand()<.6f?0xd8d4c8:R.FRand()<.5f?0xb34636:0x5a7aa0);
        const double S=R.FRandRange(4.f,11.f);
        const FVector F(std::cos(Yaw),std::sin(Yaw),0.),G(-F.Y,F.X,0.);
        const FVector P=At+FVector(0,0,.4);
        O.Quad(P-F*S-G*S*.7,P+F*S-G*S*.7+FVector(0,0,S*.25),P+F*S+G*S*.7,
               P-F*S+G*S*.7+FVector(0,0,S*.18),C);
        break;
    }
    case 4: // glass shards
        for (int32 I=R.RandRange(3,8);I>0;--I)
        {
            const FVector P=At+FVector(R.FRandRange(-18.f,18.f),R.FRandRange(-18.f,18.f),.4);
            const double A=R.FRandRange(0.f,6.28f),S=R.FRandRange(1.f,3.f);
            O.Tri(P,P+FVector(std::cos(A),std::sin(A),0.)*S,P+FVector(std::cos(A+1.7),std::sin(A+1.7),0.)*S*.7,
                  Paint(R.FRand()<.5f?0x6f8a64:0xa8b8ac));
        }
        break;
    case 5: // a beer can or a bottle cap
        if (Scan(TEXT("can"),At,Yaw,R,1.,true)) break;
        if (R.FRand()<.5f)
        {
            const FVector D(std::cos(Yaw),std::sin(Yaw),0.);
            Cylinder(O,At+FVector(0,0,3.3),At+FVector(0,0,3.3)+D*12.,3.3,3.3,12,
                     Paint(R.FRand()<.5f?0x9a9a96:0x2b4f8a),Paint(0xa0a09a));
        }
        else Cylinder(O,At,At+FVector(0,0,.6),1.4,1.4,6,Paint(0xb0a050),Paint(0xb0a050));
        break;
    case 6:
        if (Scan(TEXT("bottle"),At,Yaw,R,1.,true)) break;
        Bottle(O,At,Yaw,R.FRand()<.8f,R);
        break;
    case 7: // a plastic bag, caught and flattened
    {
        // A flattened bag stays procedural: the scanned bag is a full one.
        static const uint32 Bags[]={0xdedad2,0x2a2a2c,0x3a5a8a,0x7a2a2a};
        Lump(O,At+FVector(0,0,4.),FVector(R.FRandRange(10.f,18.f),R.FRandRange(8.f,14.f),R.FRandRange(3.f,7.f)),
             R,Paint(Bags[R.RandRange(0,3)]),1);
        break;
    }
    case 8: // half a brick
        if (Scan(TEXT("brick"),At,Yaw,R,1.,true)) break;
        Box(O,At,FVector(R.FRandRange(4.f,10.f),5.5,3.2),Yaw,Paint(R.FRand()<.7f?0x6e4a3e:0x9a948a));
        break;
    default: // a thin drift of dust and sand, the colour of the road
    {
        // Flat single-colour fans read as stickers on the scanned asphalt,
        // which carries its own dust: only the procedural road gets them.
        if (Scanner && Scanner->HasScans()) break;
        const double Radius=R.FRandRange(14.f,42.f);
        const int32 N=13;
        const FVector C=At+FVector(0,0,.3);
        const FColor Dust=Paint(R.FRand()<.5f?0x9c958a:0x8f877a);
        double Rim[N];
        for (int32 I=0;I<N;++I) Rim[I]=Radius*R.FRandRange(.35f,1.2f);
        for (int32 I=0;I<N;++I)
        {
            const double A0=2.*PI*I/N,A1=2.*PI*(I+1)/N;
            O.Tri(C,C+FVector(std::cos(A0)*Rim[I],std::sin(A0)*Rim[I],0.),
                  C+FVector(std::cos(A1)*Rim[(I+1)%N],std::sin(A1)*Rim[(I+1)%N],0.),Dust);
        }
    }
    }
}

// Unmown weeds: couch grass, wormwood, a burdock rosette. Thin two-sided
// blades, some dry and straw-coloured, some still green, bent by the wind.
static void Weeds(FOut& O,const FVector& At,double Height,FRandomStream& R)
{
    // Ready-made weeds where we have them (Poly Haven, CC0; scans.json):
    // couch grass and wild oats, nettles over 70 cm, a dandelion or a flat
    // rosette now and then; the kinds are sized for a 45 cm clump.
    if (Scanner && Scanner->HasKind(TEXT("weed")))
    {
        const double Size=FMath::Clamp(Height/45.,.45,1.7);
        for (int32 I=R.RandRange(2,4);I>0;--I)
        {
            const double A=R.FRandRange(0.f,6.28f),D=R.FRandRange(0.f,16.f);
            const float Pick=R.FRand();
            const TCHAR* Kind=Height>70. && Pick<.55f?TEXT("weed_tall"):Pick>.8f?TEXT("rosette"):TEXT("weed");
            Scan(Kind,At+FVector(std::cos(A)*D,std::sin(A)*D,0.),R.FRandRange(0.f,6.28f),R,Size,true);
        }
        return;
    }
    static const uint32 Dry[]={0xa8996a,0x9a8a58,0x8a7a4a,0xb4a87e};
    static const uint32 Green[]={0x5a6a36,0x4a5a2e,0x6a7442,0x7a8a5a};
    const int32 Blades=R.RandRange(7,16);
    const double Lean=R.FRandRange(0.f,6.28f);
    for (int32 I=0;I<Blades;++I)
    {
        const double A=R.FRandRange(0.f,6.28f),D=R.FRandRange(0.f,14.f);
        const FVector Base=At+FVector(std::cos(A)*D,std::sin(A)*D,0.);
        const double H=Height*R.FRandRange(.45f,1.15f);
        const double Bend=R.FRandRange(.08f,.35f);
        const FVector Tip=Base+FVector(std::cos(Lean+I*.4)*H*Bend,std::sin(Lean+I*.4)*H*Bend,H);
        const FVector Width=FVector(-std::sin(A),std::cos(A),0.)*R.FRandRange(.9f,2.2f);
        const bool IsDry=R.FRand()<.55f;
        O.Tri(Base-Width,Base+Width,Tip,Paint(IsDry?Dry[R.RandRange(0,3)]:Green[R.RandRange(0,3)],R.FRandRange(.8f,1.1f)));
    }
    if (R.FRand()<.3f)
        for (int32 K=0;K<5;++K)
        {
            // Burdock: big dark leaves flat over the ground.
            const double A=K*1.26+R.FRandRange(-.3f,.3f),L=R.FRandRange(22.f,40.f);
            const FVector F(std::cos(A),std::sin(A),0.),S(-F.Y,F.X,0.);
            const FVector B=At+FVector(0,0,2.);
            O.Quad(B,B+F*L*.5-S*L*.3+FVector(0,0,L*.25),B+F*L+FVector(0,0,L*.12),B+F*L*.5+S*L*.3+FVector(0,0,L*.25),
                   Paint(0x2e4a22,R.FRandRange(.8f,1.1f)));
        }
}

// A dumped load of builders' waste: broken concrete with bent rebar,
// half-bricks, a heap of earth already grown over.
static void Rubble(FOut& O,const FVector& At,FRandomStream& R)
{
    const double Size=R.FRandRange(90.f,220.f);
    if (Scan(Size>160.?TEXT("rubble"):TEXT("rubble_s"),At,R.FRandRange(0.f,6.28f),R))
    {
        for (int32 K=R.RandRange(2,5);K>0;--K)
            Weeds(O,At+FVector(R.FRandRange(-Size,Size),R.FRandRange(-Size,Size),0.),R.FRandRange(40.f,110.f),R);
        return;
    }
    Lump(O,At,FVector(Size,Size*R.FRandRange(.6f,1.f),Size*R.FRandRange(.22f,.4f)),R,Paint(0x6a5e4c),2);
    for (int32 K=R.RandRange(4,10);K>0;--K)
    {
        const double A=R.FRandRange(0.f,6.28f),D=FMath::Sqrt(R.FRand())*Size*.8;
        const FVector P=At+FVector(std::cos(A)*D,std::sin(A)*D,(1.-D/Size)*Size*.25);
        const double S=R.FRandRange(12.f,45.f);
        Box(O,P,FVector(S,S*R.FRandRange(.4f,.9f),S*R.FRandRange(.15f,.35f)),R.FRandRange(0.f,6.28f),
            Paint(R.FRand()<.6f?0x8e8a82:0x7a4a38),R.FRandRange(-.4f,.4f));
        if (R.FRand()<.4f)
        {
            const FVector Q=P+FVector(R.FRandRange(-20.f,20.f),R.FRandRange(-20.f,20.f),S*.4);
            Cylinder(O,Q,Q+FVector(R.FRandRange(-40.f,40.f),R.FRandRange(-40.f,40.f),R.FRandRange(10.f,60.f)),
                     .7,.7,4,Paint(0x4a2a1a),Paint(0x4a2a1a));
        }
    }
    for (int32 K=R.RandRange(3,7);K>0;--K)
        Weeds(O,At+FVector(R.FRandRange(-Size,Size),R.FRandRange(-Size,Size),0.),R.FRandRange(40.f,110.f),R);
}

static int32 Pick(FRandomStream& R,const float* Weights,int32 Count)
{
    float Sum=0.f;
    for (int32 I=0;I<Count;++I) Sum+=Weights[I];
    float X=R.FRand()*Sum;
    for (int32 I=0;I<Count;++I) { X-=Weights[I]; if (X<=0.f) return I; }
    return Count-1;
}

// Kinds: gravel, butts, husks, paper, glass, can, bottle, bag, brick, sand.
constexpr float Gutter[]={30,16,12,8,5,4,3,2,4,16};
constexpr float WallFoot[]={18,10,6,8,10,4,8,3,24,9};
constexpr float Lawn[]={6,6,4,22,6,6,14,16,6,14};

static bool Inside(const TArray<FVector2D>& Poly,const FVector2D& P)
{
    bool In=false;
    for (int32 I=0,J=Poly.Num()-1;I<Poly.Num();J=I++)
        if (((Poly[I].Y>P.Y)!=(Poly[J].Y>P.Y)) &&
            P.X<(Poly[J].X-Poly[I].X)*(P.Y-Poly[I].Y)/(Poly[J].Y-Poly[I].Y)+Poly[I].X) In=!In;
    return In;
}

static void Dump(FOut& O,FOut& Dirt,const FDniproDump& Site,double Z,FRandomStream& R)
{
    const FVector C(Site.At.X,Site.At.Y,Z);
    const double Yaw=Site.Yaw;
    auto At=[&](double X,double Y,double H=0.){ return C+Turn(FVector(X,Y,H),Yaw); };
    // Cracked concrete pad, half buried in dust.
    Box(O,At(0,0,-2.),FVector(230.,130.,4.5),Yaw,Paint(0x9a968c));
    // Steel containers, open, rusted through at the bottom edges.
    static const uint32 Paints[]={0x3a5a3a,0x5a4a3a,0x4a5258,0x6a3a2a};
    for (int32 I=0;I<3;++I)
    {
        if (R.FRand()<.15f) continue;
        const double X=-150.+I*150.+R.FRandRange(-12.f,12.f);
        const double Y=R.FRandRange(-20.f,20.f);
        const double Bin=Yaw+R.FRandRange(-.12f,.12f);
        const FColor Steel=Paint(Paints[(Site.Seed+I)%4],R.FRandRange(.75f,1.f));
        const FVector B=At(X,Y,2.5);
        auto P=[&](double U,double V,double H){ return B+Turn(FVector(U,V,H),Bin); };
        const double W=58.,D=42.,H=100.,Flare=8.;
        const FVector Lo[4]={P(-W,-D,0),P(W,-D,0),P(W,D,0),P(-W,D,0)};
        const FVector Hi[4]={P(-W-Flare,-D-Flare,H),P(W+Flare,-D-Flare,H),P(W+Flare,D+Flare,H),P(-W-Flare,D+Flare,H)};
        // The material is two-sided: the dark inner skin sits 3 cm inside.
        auto Inset=[&](const FVector& V){ return V+(B+Turn(FVector(0,0,(V-B).Z),Bin)-V).GetSafeNormal2D()*3.; };
        for (int32 K=0;K<4;++K)
        {
            O.Quad(Lo[K],Lo[(K+1)%4],Hi[(K+1)%4],Hi[K],Steel);
            O.Quad(Inset(Hi[K]),Inset(Hi[(K+1)%4]),Inset(Lo[(K+1)%4]),Inset(Lo[K]),Paint(0x2a2622));
        }
        // Overflowing rubbish above the rim, scanned pieces where we have them.
        if (Scanner && Scanner->HasScans())
            for (int32 K=0;K<3;++K)
                Scan(K==0?TEXT("cardboard"):K==1?TEXT("paper"):TEXT("bag"),P(R.FRandRange(-35.f,35.f),R.FRandRange(-20.f,20.f),H+6.),
                     R.FRandRange(0.f,6.28f),R);
        Lump(O,P(0,0,H-6.),FVector(W+4.,D+4.,R.FRandRange(14.f,40.f)),R,Paint(0x4a443a),1);
        for (int32 K=R.RandRange(1,3);K>0;--K)
            Lump(O,P(R.FRandRange(-40.f,40.f),R.FRandRange(-25.f,25.f),H+8.),
                 FVector(R.FRandRange(16.f,24.f),R.FRandRange(14.f,20.f),R.FRandRange(12.f,18.f)),R,
                 Paint(R.FRand()<.6f?0x222224:0x3a5a8a),1);
    }
    // The heap that never fits: bags, boxes, bottles, an old tyre.
    const double HX=R.FRandRange(-120.f,120.f),HY=R.FRand()<.5f?-170.:170.;
    Lump(O,At(HX,HY,0.),FVector(R.FRandRange(100.f,150.f),R.FRandRange(70.f,110.f),R.FRandRange(22.f,38.f)),
         R,Paint(0x2e2a24),2);
    // Scanned bags, boxes and a tyre round the heap where we have them.
    for (int32 K=0;K<7;++K)
    {
        const double A=R.FRandRange(0.f,6.28f),D=FMath::Sqrt(R.FRand());
        Scan(TEXT("bag"),At(HX+std::cos(A)*D*130.,HY+std::sin(A)*D*95.,(1.-D*D)*26.),A,R);
    }
    Scan(TEXT("cardboard"),At(HX+R.FRandRange(-90.f,90.f),HY+R.FRandRange(-60.f,60.f),4.),R.FRandRange(0.f,6.28f),R);
    Scan(TEXT("cardboard"),At(HX+R.FRandRange(-90.f,90.f),HY+R.FRandRange(-60.f,60.f),4.),R.FRandRange(0.f,6.28f),R);
    Scan(TEXT("tire"),At(HX+R.FRandRange(-110.f,110.f),HY*1.25,0.),R.FRandRange(0.f,6.28f),R);
    // Rags, rotten food, paper, tins and a crate thrown at the heap.
    auto Near=[&](double Spread){ return At(HX+R.FRandRange(-Spread,Spread),HY+R.FRandRange(-Spread*.7,Spread*.7),1.); };
    for (const TCHAR* Kind:{TEXT("rag"),TEXT("rag"),TEXT("food"),TEXT("food"),TEXT("paper"),TEXT("paper"),TEXT("can"),TEXT("can"),TEXT("crate")})
        Scan(Kind,Near(150.),R.FRandRange(0.f,6.28f),R);
    // With scanned rubbish the heap is built from it: a dozen and a half
    // pieces heaped over a low, dark mound of rot.
    const bool Scanned=Scanner && Scanner->HasScans();
    if (Scanned)
    {
        static const TCHAR* Heap[]={TEXT("paper"),TEXT("cardboard"),TEXT("food"),TEXT("rag"),TEXT("bag"),TEXT("can"),
                                    TEXT("paper"),TEXT("food"),TEXT("cardboard"),TEXT("rag")};
        for (int32 K=0;K<18;++K)
        {
            const double A=R.FRandRange(0.f,6.28f),D=FMath::Sqrt(R.FRand());
            Scan(Heap[R.RandRange(0,9)],At(HX+std::cos(A)*D*120.,HY+std::sin(A)*D*85.,(1.-D*D)*24.),A,R);
        }
    }
    // The top of the heap: torn bags, paper, rags, rotting peel.
    static const uint32 Rubbish[]={0x1c1c1e,0x1c1c1e,0xcfcac0,0x3a5a8a,0x7a6a4a,0x8a3a2a,0x4a6a3a,0xa08458};
    for (int32 K=0;K<(Scanned?6:26);++K)
    {
        const double A=R.FRandRange(0.f,6.28f),D=FMath::Sqrt(R.FRand());
        const FVector P=At(HX+std::cos(A)*D*120.,HY+std::sin(A)*D*85.,(1.-D*D)*30.);
        const double Sz=R.FRandRange(6.f,17.f);
        Lump(O,P,FVector(Sz,Sz*R.FRandRange(.6f,1.f),Sz*R.FRandRange(.4f,.8f)),R,
             Paint(Rubbish[R.RandRange(0,7)],R.FRandRange(.75f,1.f)),R.FRand()<.4f?1:0);
    }
    for (int32 K=Scanned?0:R.RandRange(5,10);K>0;--K)
    {
        const FVector P=At(HX+R.FRandRange(-150.f,150.f),HY+R.FRandRange(-110.f,110.f),0.);
        const float Roll=R.FRand();
        if (Roll<.45f)
            Lump(O,P+FVector(0,0,18.),FVector(R.FRandRange(20.f,32.f),R.FRandRange(18.f,26.f),R.FRandRange(16.f,24.f)),
                 R,Paint(R.FRand()<.6f?0x1e1e20:R.FRand()<.5f?0x3a5a8a:0xd8d4c8),1);
        else if (Roll<.7f)
            Box(O,P,FVector(R.FRandRange(14.f,30.f),R.FRandRange(12.f,24.f),R.FRandRange(8.f,20.f)),
                R.FRandRange(0.f,6.28f),Paint(0xa08458,R.FRandRange(.7f,1.f)),R.FRandRange(-.2f,.2f));
        else Bottle(O,P,R.FRandRange(0.f,6.28f),true,R);
    }
    if (!Scanned && R.FRand()<.6f)
    {
        const FVector T=At(R.FRandRange(-200.f,200.f),-HY*.8,0.);
        Cylinder(O,T,T+FVector(0,0,17.),32.,32.,28,Paint(0x1a1a1a),Paint(0x101010));
    }
    for (int32 K=0;K<14;++K)
        Litter1(O,Dirt,At(R.FRandRange(-320.f,320.f),R.FRandRange(-260.f,260.f),0.),R.RandRange(0,9),R);
    if (Scanned)
    {
        // What a yard keeps by its bins (Megascans scans, their own dice so
        // the rest of the site stays put): a rusty drum or one on its side,
        // a pallet, a galvanised bucket, a sheet of roofing iron, and on some
        // pads a foundation block or a pipe left over from building work.
        FRandomStream J(Site.Seed*7919+13);
        const double Away=HY>0.?-1.:1.;
        auto Pick=[&](){ return J.FRand()<.5f?-1.:1.; };
        if (J.FRand()<.55f)
            Scan(TEXT("barrel"),At(Pick()*J.FRandRange(250.f,320.f),J.FRandRange(-70.f,70.f),0.),J.FRandRange(0.f,6.28f),J,1.,true);
        if (J.FRand()<.22f)
            Scan(TEXT("barrel_down"),At(J.FRandRange(-180.f,180.f),Away*J.FRandRange(200.f,250.f),0.),J.FRandRange(0.f,6.28f),J,1.,true);
        if (J.FRand()<.45f)
            Scan(TEXT("pallet"),At(J.FRandRange(-220.f,220.f),Away*J.FRandRange(185.f,235.f),0.),Yaw+J.FRandRange(-.5f,.5f),J,1.,true);
        if (J.FRand()<.35f)
            Scan(TEXT("bucket"),At(Pick()*J.FRandRange(230.f,300.f),J.FRandRange(-120.f,120.f),0.),J.FRandRange(0.f,6.28f),J,1.,true);
        if (J.FRand()<.3f)
            Scan(TEXT("sheet"),At(J.FRandRange(-200.f,200.f),-Away*J.FRandRange(230.f,280.f),2.),Yaw+J.FRandRange(-.6f,.6f),J,1.,true);
        const float Works=J.FRand();
        if (Works<.22f)
            Scan(TEXT("block"),At(J.FRandRange(-80.f,80.f),Away*J.FRandRange(270.f,310.f),0.),Yaw+J.FRandRange(-.12f,.12f),J,1.,true);
        else if (Works<.36f)
            Scan(TEXT("pipe"),At(J.FRandRange(-150.f,150.f),Away*J.FRandRange(280.f,320.f),0.),Yaw+J.FRandRange(-.3f,.3f),J,1.,true);
        else if (Works<.44f)
            Scan(TEXT("pallets"),At(Pick()*J.FRandRange(280.f,330.f),J.FRandRange(-60.f,60.f),0.),Yaw+J.FRandRange(-.2f,.2f),J,1.,true);
    }
    if (Site.Fire)
    {
        // A rusty oil drum with charred rubbish, and the ash around it.
        const FVector B=At(300.,0.,0.);
        Cylinder(O,B,B+FVector(0,0,88.),29.,29.,28,Paint(0x5a3220),Paint(0x141210));
        for (const double Z:{29.,59.})
            Cylinder(O,B+FVector(0,0,Z),B+FVector(0,0,Z+2.4),30.,30.,28,Paint(0x4a2a1a),Paint(0x4a2a1a));
        Lump(O,B+FVector(0,0,84.),FVector(26.,26.,9.),R,Paint(0x1a1614),1);
        for (int32 I=0;I<12;++I)
        {
            const double A0=2.*PI*I/12,A1=2.*PI*(I+1)/12,Rr=R.FRandRange(70.f,110.f);
            Dirt.Tri(B+FVector(0,0,.5),B+FVector(std::cos(A0)*Rr,std::sin(A0)*Rr,.5),
                     B+FVector(std::cos(A1)*Rr,std::sin(A1)*Rr,.5),Paint(0x2a2622));
        }
    }
}
}

int32 ADniproDistrict::TileAt(const FVector2D& Point) const
{
    const int32 X=FMath::FloorToInt32((Point.X-GridOrigin.X)/14000.),Y=FMath::FloorToInt32((Point.Y-GridOrigin.Y)/14000.);
    if (X<0 || X>=GridW || Y<0 || Y>=GridH) return INDEX_NONE;
    return TileGrid[X+Y*GridW];
}

void ADniproDistrict::ReadNineties(const FJsonObject& Data)
{
    // The tile grid of the map, whatever its bounds: 140 m cells from the
    // south-west corner of the outermost tiles.
    FBox2D Extent(ForceInit);
    for (const auto& Tile:Tiles) Extent+=Tile.Center;
    GridOrigin=Extent.Min-FVector2D(7000.,7000.);
    GridW=FMath::RoundToInt32((Extent.Max.X-Extent.Min.X)/14000.)+1;
    GridH=FMath::RoundToInt32((Extent.Max.Y-Extent.Min.Y)/14000.)+1;
    TileGrid.Init(INDEX_NONE,GridW*GridH);
    for (int32 I=0;I<Tiles.Num();++I)
    {
        const int32 X=FMath::RoundToInt32((Tiles[I].Center.X-GridOrigin.X-7000.)/14000.);
        const int32 Y=FMath::RoundToInt32((Tiles[I].Center.Y-GridOrigin.Y-7000.)/14000.);
        if (X>=0 && X<GridW && Y>=0 && Y<GridH) TileGrid[X+Y*GridW]=I;
    }
    auto Corner=[](const TSharedPtr<FJsonValue>& Point)
    {
        const auto& XY=Point->AsArray();
        return FVector2D(DniproSpace::Location(XY[0]->AsNumber(),XY[1]->AsNumber()));
    };
    const TArray<TSharedPtr<FJsonValue>>* Water=nullptr;
    if (Data.TryGetArrayField(TEXT("water"),Water))
        for (const auto& Item:*Water)
        {
            auto& Poly=Bare.AddDefaulted_GetRef();
            for (const auto& Point:Item->AsArray()) Poly.Add(Corner(Point));
        }
    // The sand reaches some 20 m inland from the line of the beach
    // (tools/unreal/beach.py, terrain).
    const TSharedPtr<FJsonObject>* City=nullptr;
    const TArray<TSharedPtr<FJsonValue>>* Shore=nullptr;
    if (Data.TryGetObjectField(TEXT("city"),City) && (*City)->TryGetArrayField(TEXT("beach"),Shore) && Shore->Num()==2)
    {
        const FVector2D A=Corner((*Shore)[0]),B=Corner((*Shore)[1]);
        const FVector2D Bank=(B-A).GetSafeNormal(),Inland(Bank.Y,-Bank.X);
        Bare.Add({A,B,B+Inland*2050.,A+Inland*2050.});
    }
    const TArray<TSharedPtr<FJsonValue>>* Buildings=nullptr;
    if (!Data.TryGetArrayField(TEXT("buildings"),Buildings)) return;
    for (const auto& Item:*Buildings)
    {
        auto& Poly=Footprints.AddDefaulted_GetRef();
        for (const auto& Point:Item->AsArray())
        {
            const auto& XY=Point->AsArray();
            Poly.Add(FVector2D(DniproSpace::Location(XY[0]->AsNumber(),XY[1]->AsNumber())));
        }
        if (Poly.Num()>1 && Poly[0].Equals(Poly.Last(),1.)) Poly.Pop();
    }
    // One site by every second large block, off the long side, clear of the
    // roads and of other buildings.
    for (int32 B=0;B<Footprints.Num();++B)
    {
        const auto& Poly=Footprints[B];
        if (Poly.Num()<3) continue;
        double Area=0.;
        FVector2D Mid=FVector2D::ZeroVector;
        for (int32 I=0,J=Poly.Num()-1;I<Poly.Num();J=I++)
        {
            Area+=Poly[J].X*Poly[I].Y-Poly[I].X*Poly[J].Y;
            Mid+=Poly[I];
        }
        Area=FMath::Abs(Area)*.5/1.e4;
        Mid/=Poly.Num();
        if (Area<260. || (B*7919)%5>1) continue;
        int32 Long=0;
        for (int32 I=0;I<Poly.Num();++I)
            if (FVector2D::DistSquared(Poly[I],Poly[(I+1)%Poly.Num()])>
                FVector2D::DistSquared(Poly[Long],Poly[(Long+1)%Poly.Num()])) Long=I;
        const FVector2D A=Poly[Long],E=Poly[(Long+1)%Poly.Num()];
        const FVector2D Along=(E-A).GetSafeNormal();
        FVector2D Out(-Along.Y,Along.X);
        const FVector2D Edge=A+(E-A)*(.25+.5*((B*37)%100)/100.);
        if (FVector2D::DotProduct(Out,Edge-Mid)<0.) Out=-Out;
        const FVector2D Spot=Edge+Out*900.;
        bool Clear=true;
        for (const auto& Other:Footprints)
            if (Other.Num()>2 && Nineties::Inside(Other,Spot)) { Clear=false; break; }
        if (!Clear) continue;
        const int32 Index=TileAt(Spot);
        if (Index==INDEX_NONE) continue;
        for (const auto& Lane:Tiles[Index].Roads)
        {
            const FVector2D Off=Spot-Lane.Start;
            const double S=FMath::Clamp(FVector2D::DotProduct(Off,Lane.Forward),0.,Lane.Length);
            if ((Off-Lane.Forward*S).Size()<Lane.HalfWidth+520.) { Clear=false; break; }
        }
        if (!Clear) continue;
        auto& Site=Dumps.AddDefaulted_GetRef();
        Site.At=Spot;
        Site.Yaw=std::atan2(Along.Y,Along.X);
        Site.Seed=B;
        Site.Fire=(B*131)%7==0;
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_NINETIES blocks=%d dumps=%d"),Footprints.Num(),Dumps.Num());
}

void ADniproDistrict::MapGround(const FDniproTile& Tile,FDniproStock& Out) const
{
    using namespace Nineties;
    // Unset cells read as street level. Sunken ground (the ATB forecourt,
    // details/terrace.py) has no grass above it, so its floor is the highest.
    Out.Ground.Init(-1.e6f,Side*Side);
    Out.Hard.Init(false,Side*Side);
    const FVector2D Origin=Tile.Center-FVector2D(TileHalf,TileHalf);
    for (const auto& Part:Out.Parts)
    {
        if (Part.Buffers.SectionLocalBox.Min.Z>80.) continue;
        const auto& V=Part.Buffers.ProcVertexBuffer;
        const auto& Id=Part.Buffers.ProcIndexBuffer;
        static const TSet<FString> Soft={TEXT("dkgrass"),TEXT("dkearth"),TEXT("dkfilth"),TEXT("dkrubble"),TEXT("dgravel"),TEXT("dksand")};
        const bool Firm=!Soft.Contains(Part.Surface);
        for (int32 I=0;I+2<Id.Num();I+=3)
        {
            const FVector A=V[Id[I]].Position,B=V[Id[I+1]].Position,C=V[Id[I+2]].Position;
            if (FMath::Max3(A.Z,B.Z,C.Z)>80.) continue;
            const FVector N=FVector::CrossProduct(B-A,C-A);
            if (FMath::Abs(N.GetSafeNormal().Z)<.85) continue;
            const int32 X0=FMath::Max(0,FMath::FloorToInt32((FMath::Min3(A.X,B.X,C.X)-Origin.X)/Cell));
            const int32 X1=FMath::Min(Side-1,FMath::FloorToInt32((FMath::Max3(A.X,B.X,C.X)-Origin.X)/Cell));
            const int32 Y0=FMath::Max(0,FMath::FloorToInt32((FMath::Min3(A.Y,B.Y,C.Y)-Origin.Y)/Cell));
            const int32 Y1=FMath::Min(Side-1,FMath::FloorToInt32((FMath::Max3(A.Y,B.Y,C.Y)-Origin.Y)/Cell));
            const double Det=(B.Y-C.Y)*(A.X-C.X)+(C.X-B.X)*(A.Y-C.Y);
            if (FMath::Abs(Det)<1.e-6) continue;
            for (int32 Y=Y0;Y<=Y1;++Y) for (int32 X=X0;X<=X1;++X)
            {
                const double PX=Origin.X+(X+.5)*Cell,PY=Origin.Y+(Y+.5)*Cell;
                const double L1=((B.Y-C.Y)*(PX-C.X)+(C.X-B.X)*(PY-C.Y))/Det;
                const double L2=((C.Y-A.Y)*(PX-C.X)+(A.X-C.X)*(PY-C.Y))/Det;
                const double L3=1.-L1-L2;
                if (L1<-.001 || L2<-.001 || L3<-.001) continue;
                float& H=Out.Ground[X+Y*Side];
                const float Z=float(L1*A.Z+L2*B.Z+L3*C.Z);
                if (Z<H) continue;
                H=Z;
                Out.Hard[X+Y*Side]=Firm;
            }
        }
    }
}

bool ADniproDistrict::HardAt(const FVector2D& Point) const
{
    using namespace Nineties;
    const int32 Index=TileAt(Point);
    if (Index==INDEX_NONE || Tiles[Index].Hard.Num()!=Side*Side) return false;
    const FVector2D Local=Point-(Tiles[Index].Center-FVector2D(TileHalf,TileHalf));
    const int32 CX=FMath::Clamp(FMath::FloorToInt32(Local.X/Cell),0,Side-1);
    const int32 CY=FMath::Clamp(FMath::FloorToInt32(Local.Y/Cell),0,Side-1);
    return Tiles[Index].Hard[CX+CY*Side];
}

float ADniproDistrict::GroundAt(const FVector2D& Point) const
{
    using namespace Nineties;
    const int32 Index=TileAt(Point);
    if (Index==INDEX_NONE || Tiles[Index].Ground.Num()!=Side*Side) return 0.f;
    const FVector2D Local=Point-(Tiles[Index].Center-FVector2D(TileHalf,TileHalf));
    const int32 CX=FMath::Clamp(FMath::FloorToInt32(Local.X/Cell),0,Side-1);
    const int32 CY=FMath::Clamp(FMath::FloorToInt32(Local.Y/Cell),0,Side-1);
    const float H=Tiles[Index].Ground[CX+CY*Side];
    return H<-1.e5f?0.f:H;
}

void ADniproDistrict::Litter(FDniproTile& Tile,FDniproStock& Out)
{
    using namespace Nineties;
    TArray<FDniproPart> Parts;
    Parts.SetNum(2);
    Parts[0].Surface=TEXT("white");
    Parts[1].Surface=TEXT("dkearth");
    for (auto& P:Parts)
    {
        P.Buffers.bEnableCollision=false;
        P.Buffers.bSectionVisible=true;
        P.Buffers.SectionLocalBox.Init();
    }
    FOut O(Parts[0].Buffers),Dirt(Parts[1].Buffers);
    ScanBatch=&Out.Batch;
    Nineties::Scanner=this;
    {
        // Beds and weed patches the world data places.
        FRandomStream Flora(4127+int32(Tile.Center.X*.01)*31+int32(Tile.Center.Y*.01));
        for (const auto& F:Tile.Flora) PlaceScan(F.Kind,F.At,F.Yaw,Flora,F.Scale,true);
        for (const auto& S:Tile.Spots) Dress(S);
    }
    ON_SCOPE_EXIT
    {
        ScanBatch=nullptr;
        Nineties::Scanner=nullptr;
    };
    const int32 Index=Tiles.IndexOfByPredicate([&](const FDniproTile& T){return &T==&Tile;});
    FRandomStream R(9173+Index*131);
    const FBox2D Square(Tile.Center-FVector2D(TileHalf,TileHalf),Tile.Center+FVector2D(TileHalf,TileHalf));
    auto Ground=[&](const FVector2D& P){ return double(GroundAt(P)); };

    // Gutters: gravel, butts and husks swept to the kerb, sand washed over it.
    for (const auto& Lane:Tile.Roads)
    {
        const FVector2D Right(-Lane.Forward.Y,Lane.Forward.X);
        for (const double SideSign:{-1.,1.})
            for (double S=R.FRandRange(0.f,30.f);S<Lane.Length;S+=R.FRandRange(18.f,45.f))
            {
                const double In=R.FRandRange(4.f,60.f);
                const FVector2D P=Lane.Start+Lane.Forward*S+Right*SideSign*(Lane.HalfWidth*.97-In);
                if (!Square.IsInside(P) || R.FRand()>.85f) continue;
                const FVector2D Road=P-Right*SideSign*80.;
                const double Z=FMath::Min(Ground(P),Ground(Road));
                Litter1(O,Dirt,FVector(P.X,P.Y,Z),Pick(R,Gutter,10),R);
                // Weeds push up through the crack between the kerb and the road.
                if (R.FRand()<.16f) Weeds(O,FVector(P.X,P.Y,Z),R.FRandRange(15.f,45.f),R);
            }
    }
    // Wall feet: rubble, bottles and broken glass along the blocks.
    TArray<int32> Local;
    for (int32 B=0;B<Footprints.Num();++B)
    {
        const auto& Poly=Footprints[B];
        if (Poly.Num()<3) continue;
        FVector2D Mid=FVector2D::ZeroVector;
        for (const auto& P:Poly) Mid+=P;
        Mid/=Poly.Num();
        if (!Square.IsInside(Mid)) continue;
        Local.Add(B);
        for (int32 I=0;I<Poly.Num();++I)
        {
            const FVector2D A=Poly[I],E=Poly[(I+1)%Poly.Num()];
            const double Length=(E-A).Size();
            if (Length<50.) continue;
            const FVector2D Along=(E-A)/Length;
            FVector2D Away(-Along.Y,Along.X);
            if (FVector2D::DotProduct(Away,(A+E)*.5-Mid)<0.) Away=-Away;
            for (double S=R.FRandRange(0.f,50.f);S<Length;S+=R.FRandRange(30.f,75.f))
            {
                const FVector2D P=A+Along*S+Away*R.FRandRange(18.f,95.f);
                const FVector At(P.X,P.Y,Ground(P));
                // Beside a kiosk the height map may answer with its roof.
                if (At.Z>25.) continue;
                if (R.FRand()<.75f) Litter1(O,Dirt,At,Pick(R,WallFoot,10),R);
                if (R.FRand()<.35f) Weeds(O,At+FVector(Away.X,Away.Y,0.)*20.,R.FRandRange(35.f,120.f),R);
            }
        }
    }
    // Lawns and yards: litter in the grass and bare, trodden earth.
    for (int32 K=0;K<1700;++K)
    {
        const FVector2D P(R.FRandRange(Square.Min.X,Square.Max.X),R.FRandRange(Square.Min.Y,Square.Max.Y));
        const double Z=Ground(P);
        if (Z>2.5) continue;
        bool Blocked=false;
        for (const int32 B:Local) if (Nineties::Inside(Footprints[B],P)) { Blocked=true; break; }
        for (const auto& Poly:Bare) if (!Blocked && Nineties::Inside(Poly,P)) Blocked=true;
        if (Blocked) continue;
        const float Roll=R.FRand();
        // Nothing grows through sound paving, and no bare earth lies on it.
        if (Roll<.62f && HardAt(P)) continue;
        if (Roll<.42f) { Weeds(O,FVector(P.X,P.Y,Z),R.FRandRange(30.f,130.f),R); continue; }
        if (Roll<.445f) { Rubble(O,FVector(P.X,P.Y,Z),R); continue; }
        if (Roll<.62f)
        {
            const double Radius=R.FRandRange(60.f,190.f);
            const int32 N=40;
            const FVector C(P.X,P.Y,Z+.6);
            double Rim[N];
            const double Phase[]={R.FRandRange(0.f,6.28f),R.FRandRange(0.f,6.28f),R.FRandRange(0.f,6.28f),R.FRandRange(0.f,6.28f)};
            for (int32 I=0;I<N;++I)
            {
                const double A=2.*PI*I/N;
                Rim[I]=Radius*(.82+.2*std::sin(2.*A+Phase[0])+.12*std::sin(3.*A+Phase[1])+.07*std::sin(7.*A+Phase[2])+.05*std::sin(13.*A+Phase[3]));
            }
            for (int32 I=0;I<N;++I)
            {
                const double A0=2.*PI*I/N,A1=2.*PI*(I+1)/N;
                Dirt.Tri(C,C+FVector(std::cos(A0)*Rim[I],std::sin(A0)*Rim[I],0.),
                         C+FVector(std::cos(A1)*Rim[(I+1)%N],std::sin(A1)*Rim[(I+1)%N],0.),Nineties::Paint(0xcfc0a2));
            }
        }
        else Litter1(O,Dirt,FVector(P.X,P.Y,Z),Pick(R,Lawn,10),R);
    }
    for (const auto& Site:Dumps)
        if (Square.IsInside(Site.At))
        {
            FRandomStream Own(Site.Seed*29+3);
            Dump(O,Dirt,Site,Ground(Site.At),Own);
        }
    // Pieces small enough to go up in a frame each. Every triangle has its own
    // three vertices here, in order.
    constexpr int32 Piece=3*16000;
    for (const auto& P:Parts)
    {
        const auto& V=P.Buffers.ProcVertexBuffer;
        for (int32 At=0;At<V.Num();At+=Piece)
        {
            auto& Cut=Out.Parts.AddDefaulted_GetRef();
            Cut.Surface=P.Surface;
            auto& B=Cut.Buffers;
            B.bEnableCollision=false;
            B.bSectionVisible=true;
            B.SectionLocalBox.Init();
            B.ProcVertexBuffer.Append(V.GetData()+At,FMath::Min(Piece,V.Num()-At));
            B.ProcIndexBuffer.Reserve(B.ProcVertexBuffer.Num());
            for (int32 I=0;I<B.ProcVertexBuffer.Num();++I)
            {
                B.ProcIndexBuffer.Add(I);
                B.SectionLocalBox+=B.ProcVertexBuffer[I].Position;
            }
        }
    }
}

// Scanned props for a yard, a garage door, a gate, a stall or a kiosk. Each
// spot rolls its own dice, so the same yard always keeps the same things.
void ADniproDistrict::Dress(const FDniproSpot& S)
{
    FRandomStream R(int32(S.At.X*.37)^int32(S.At.Y*.53)^(S.Group*7919+11));
    // The map heading turned into the world: out along O, sideways along A.
    const FVector2D O(std::sin(S.Out),std::cos(S.Out)),A(-O.Y,O.X);
    const double Face=UE_HALF_PI-S.Out,Wall=Face+UE_HALF_PI;
    // The floor, not an awning or a roof over it: the lowest of the height
    // map here and a metre and a half and three metres further out.
    auto P=[&](double D,double Side,double Up=0.)
    {
        const FVector2D Q=S.At+O*D+A*Side;
        const double Floor=FMath::Min3(GroundAt(Q),GroundAt(Q+O*150.),GroundAt(Q+O*300.));
        return FVector(Q.X,Q.Y,Floor+Up);
    };
    auto Put=[&](const TCHAR* Kind,const FVector& At,double Yaw,double Scale=1.){ PlaceScan(FName(Kind),At,Yaw,R,Scale,true); };
    auto Any=[&](){ return double(R.FRandRange(0.f,6.28f)); };
    auto Side=[&](double Reach){ return double(R.FRandRange(-float(Reach),float(Reach))); };
    switch (S.Group)
    {
    case 0:
    {
        // Firewood stacked against the shed, a churn, a bucket, a barrow.
        if (R.FRand()<.5f)
        {
            const double At=Side(90.);
            Put(TEXT("logs"),P(22.,At),Wall+R.FRandRange(-.06f,.06f));
            if (R.FRand()<.5f) Put(TEXT("logs"),P(22.,At+R.FRandRange(78.f,90.f)),Wall+R.FRandRange(-.06f,.06f));
        }
        if (R.FRand()<.2f) Put(TEXT("barrel"),P(40.,(R.FRand()<.5f?-1.:1.)*R.FRandRange(125.f,165.f)),Any());
        if (R.FRand()<.28f) Put(TEXT("churn"),P(R.FRandRange(30.f,60.f),Side(150.)),Any());
        if (R.FRand()<.16f) Put(TEXT("barrow"),P(R.FRandRange(55.f,70.f),Side(100.)),Wall+R.FRandRange(-.3f,.3f));
        if (R.FRand()<.25f) Put(TEXT("bucket"),P(R.FRandRange(25.f,55.f),Side(160.)),Any());
        if (R.FRand()<.12f) Put(TEXT("container"),P(R.FRandRange(25.f,45.f),Side(160.)),Any());
        if (R.FRand()<.12f) Put(TEXT("crate_old"),P(R.FRandRange(30.f,55.f),Side(150.)),Any());
        break;
    }
    case 1:
    case 2:
    {
        // Outside a garage: a radiator against the wall, cans, tyres, a drum.
        if (R.FRand()>(S.Group==1?.42f:.8f)) break;
        const double At=Side(S.Group==1?90.:120.);
        const float Roll=R.FRand();
        if (Roll<.25f)
        {
            Put(TEXT("tire"),P(45.,At),Any());
            if (R.FRand()<.5f) Put(TEXT("tire"),P(50.,At+R.FRandRange(55.f,70.f)),Any());
        }
        else if (Roll<.42f) Put(TEXT("radiator"),P(10.,At),Wall+R.FRandRange(-.08f,.08f));
        else if (Roll<.62f)
        {
            Put(TEXT("jerrycan"),P(22.,At),Any());
            if (R.FRand()<.5f) Put(TEXT("container"),P(22.,At+R.FRandRange(38.f,50.f)),Any());
        }
        else if (Roll<.8f) Put(TEXT("barrel"),P(38.,At),Any());
        else if (S.Group==2 && Roll<.9f) Put(TEXT("logs"),P(22.,At),Wall);
        else Put(TEXT("crate_old"),P(28.,At),Any());
        if (S.Group==2 && R.FRand()<.4f) Put(TEXT("sheet"),P(60.,At+R.FRandRange(-160.f,160.f),2.),Any());
        break;
    }
    case 3:
    case 4:
    {
        // In front of a stall or a kiosk: plastic crates stacked two or three
        // high, old wooden crates, sacks of potatoes on a pallet.
        const double Front=45.,Reach=S.Group==3?140.:110.;
        const int32 Stacks=R.RandRange(2,4);
        for (int32 K=0;K<Stacks;++K)
        {
            const double At=-Reach+2.*Reach*(K+R.FRandRange(.2f,.8f))/Stacks;
            const double Yaw=Wall+R.FRandRange(-.12f,.12f);
            if (R.FRand()<.55f)
                for (int32 H=R.RandRange(1,3)-1;H>=0;--H) Put(TEXT("crate_plastic"),P(Front+20.,At,H*32.),Yaw+R.FRandRange(-.05f,.05f));
            else
                for (int32 H=R.RandRange(1,2)-1;H>=0;--H) Put(TEXT("crate_old"),P(Front+18.,At,H*24.),Yaw+R.FRandRange(-.08f,.08f));
        }
        if (R.FRand()<.6f)
        {
            const double At=(R.FRand()<.5f?-1.:1.)*(Reach+40.);
            Put(TEXT("pallet"),P(Front+50.,At),Wall);
            for (int32 K=R.RandRange(2,3);K>0;--K)
                Put(TEXT("sack"),P(Front+50.+R.FRandRange(-20.f,20.f),At+R.FRandRange(-35.f,35.f),12.),Any());
        }
        else
            for (int32 K=R.RandRange(1,2);K>0;--K) Put(TEXT("sack"),P(Front+R.FRandRange(30.f,60.f),Side(Reach)),Any());
        if (R.FRand()<.5f) Put(TEXT("cardboard"),P(Front+R.FRandRange(40.f,80.f),Side(Reach)),Any());
        break;
    }
    default: break;
    }
}
