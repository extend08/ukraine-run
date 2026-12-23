// The regulars of the container sites: men swaying over a bottle by the bins,
// one sitting on the ground by the burning drum, one sleeping it off in the
// grass. They never walk; posed with the same articulated adults as the
// passers-by. Also feeds the birds and the drum smoke around the player.
#include "DniproPawn.h"

#include "AirLife.h"
#include "ArcadeFX.h"
#include "DniproDistrict.h"
#include "ProceduralMeshComponent.h"
#include <cmath>

namespace StreetLife
{
void Show(FNeighbour& N,bool Visible);
}

namespace Drunks
{
constexpr int32 Slots=6,PerSite=3;
enum EKind { Standing=0, Sitting=1, Lying=2, Absent=3 };

static FQuat R(double Pitch,double Yaw,double Roll) { return FRotator(Pitch,Yaw,Roll).Quaternion(); }

static UProceduralMeshComponent* MakeBottle(ADniproDistrict* City,UMaterialInterface* Material)
{
    TArray<FVector> P,N;
    TArray<int32> I;
    TArray<FLinearColor> C;
    TArray<FProcMeshTangent> T;
    // Lathe: body, shoulder, neck. Half a litre of cheap port, dark glass.
    const double Ring[][2]={{0.,3.5},{17.,3.5},{21.,2.2},{24.,1.3},{29.,1.3}};
    const int32 Segs=8,Rings=5;
    for (int32 J=0;J<Rings;++J)
        for (int32 K=0;K<=Segs;++K)
        {
            const double A=2.*PI*K/Segs;
            P.Add(FVector(std::cos(A)*Ring[J][1],std::sin(A)*Ring[J][1],Ring[J][0]));
            N.Add(FVector(std::cos(A),std::sin(A),.1).GetSafeNormal());
            C.Add(J==Rings-1?FLinearColor(.06f,.05f,.02f):FLinearColor(.025f,.055f,.02f));
            T.Add(FProcMeshTangent(FVector(-std::sin(A),std::cos(A),0.),false));
        }
    for (int32 J=0;J+1<Rings;++J)
        for (int32 K=0;K<Segs;++K)
        {
            const int32 A=J*(Segs+1)+K,B=A+Segs+1;
            I.Append({A,A+1,B+1,A,B+1,B});
        }
    auto* Mesh=NewObject<UProceduralMeshComponent>(City,NAME_None,RF_Transient);
    Mesh->SetupAttachment(City->GetRootComponent());
    Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
    Mesh->SetCanEverAffectNavigation(false);
    Mesh->CreateMeshSection_LinearColor(0,P,I,N,{},C,T,false);
    Mesh->SetMaterial(0,Material);
    Mesh->SetVisibility(false);
    Mesh->RegisterComponent();
    return Mesh;
}
}

bool ADniproPawn::PrepareDrunks(const TArray<FVector>& Human)
{
    using namespace Drunks;
    for (int32 I=0;I<Slots;++I)
    {
        auto& N=Drunks.AddDefaulted_GetRef();
        N.Species=0;
        N.Pivots=Human;
        // Worn jackets and dark trousers of the adult wardrobe.
        static const int32 Men[]={0,2,6};
        const int32 Style=Men[I%3];
        N.Parts=City->Articulate(FString::Printf(TEXT("Models/Locals/adult%d.dmesh"),Style),N.Pivots);
        if (N.Parts.Num()!=N.Pivots.Num()) return false;
        N.Scale=.95+.012*((I*5)%7);
        N.Rate=1.+.17*I;
        for (auto* Part:N.Parts) Part->SetWorldScale3D(FVector(N.Scale));
        StreetLife::Show(N,false);
        Bottles.Add(MakeBottle(City,City->Surface(TEXT("white"))));
        DrunkSite.Add(INDEX_NONE);
        DrunkKind.Add(Absent);
        DrunkSpot.Add(FVector::ZeroVector);
    }
    return true;
}

void ADniproPawn::PoseDrunk(int32 Index,double Time)
{
    using namespace Drunks;
    auto& N=Drunks[Index];
    const auto& P=N.Pivots;
    const int32 Kind=DrunkKind[Index];
    const double S=N.Scale,Seed=N.Rate*7.1;
    const FQuat Facing=R(0,FMath::RadiansToDegrees(N.Heading),0);
    const FVector Ground(DrunkSpot[Index].X,DrunkSpot[Index].Y,DrunkSpot[Index].Z);
    FQuat Root,Torso,Head,Arm[2],Fore[2],Thigh[2],Calf[2];
    FVector Pelvis;
    double Drink=0.;
    if (Kind==Standing)
    {
        const double Sway=std::sin(Time*.83+Seed),Sway2=std::sin(Time*1.31+2.*Seed);
        const double Cycle=std::fmod(Time*.09+Seed*.37,1.);
        Drink=FMath::SmoothStep(0.,.07,Cycle)*(1.-FMath::SmoothStep(.2,.28,Cycle));
        Root=Facing*R(1.8*Sway2,0,4.2*Sway);
        Pelvis=Ground+FVector(0,0,88.*S)+Facing.RotateVector(FVector(0.,3.*Sway,0.));
        Torso=R(-5.+3.*Drink,0,2.*Sway);
        Head=R(-14.+40.*Drink,9.*std::sin(Time*.5+Seed)*(1.-Drink),7.*Sway);
        Arm[0]=R(5.,0,-6.);
        Fore[0]=R(14.,0,0);
        Arm[1]=R(FMath::Lerp(14.,72.,Drink),FMath::Lerp(0.,-28.,Drink),FMath::Lerp(5.,-12.,Drink));
        Fore[1]=R(FMath::Lerp(38.,122.,Drink),0,0);
        for (int32 J=0;J<2;++J)
        {
            Thigh[J]=R(4.,0,J?3.5:-3.5);
            Calf[J]=R(-8.,0,0);
        }
    }
    else if (Kind==Sitting)
    {
        // On the ground, back to the bin or the drum, knees up.
        const double Breath=std::sin(Time*1.2+Seed);
        Root=Facing;
        Pelvis=Ground+FVector(0,0,13.*S);
        Torso=R(16.+1.2*Breath,0,4.);
        Head=R(-30.+4.*std::sin(Time*.21+Seed),12.*std::sin(Time*.13+Seed),14.);
        Thigh[0]=R(108.,-8.,0);  Calf[0]=R(-80.,0,0);
        Thigh[1]=R(90.,10.,0);   Calf[1]=R(-6.,0,0);
        Arm[0]=R(48.,0,-10.);    Fore[0]=R(34.,0,0);
        Arm[1]=R(34.,0,12.);     Fore[1]=R(58.,0,0);
    }
    else
    {
        // Flat on his back in the grass, one knee up, an arm flung out.
        const double Breath=std::sin(Time*1.05+Seed);
        Root=Facing*R(86.,0,16.);
        Pelvis=Ground+FVector(0,0,12.*S);
        Torso=R(1.5*Breath,0,0);
        Head=R(-6.,0,24.);
        Arm[0]=R(8.,0,-78.);     Fore[0]=R(22.,0,0);
        Arm[1]=R(32.,0,22.);     Fore[1]=R(84.,0,0);
        Thigh[0]=R(2.,0,-7.);    Calf[0]=R(-4.,0,0);
        Thigh[1]=R(42.,0,6.);    Calf[1]=R(-74.,0,0);
    }
    const FVector P0=P[0];
    auto Place=[&](int32 Part,const FVector& Pivot,const FQuat& Local)
    {
        N.Parts[Part]->SetWorldLocationAndRotation(Pelvis+Root.RotateVector(Pivot*S),Root*Local);
    };
    Place(0,FVector::ZeroVector,Torso);
    const FVector Neck=Torso.RotateVector(P[1]-P0);
    const FQuat Skull=Torso*Head;
    Place(1,Neck,Skull);
    Place(12,Neck+Skull.RotateVector(P[12]-P[1]),Skull);
    FVector Hand=FVector::ZeroVector;
    FQuat HandQ=FQuat::Identity;
    for (int32 J=0;J<2;++J)
    {
        const int32 Upper=2+J,Lower=6+J,Hip=4+J,Knee=8+J,Foot=10+J;
        const FVector Shoulder=Torso.RotateVector(P[Upper]-P0);
        const FQuat UpperQ=Torso*Arm[J];
        Place(Upper,Shoulder,UpperQ);
        const FVector Elbow=Shoulder+UpperQ.RotateVector(P[Lower]-P[Upper]);
        const FQuat LowerQ=UpperQ*Fore[J];
        Place(Lower,Elbow,LowerQ);
        if (J==1) { Hand=Elbow+LowerQ.RotateVector(FVector(0,0,-27.)); HandQ=LowerQ; }
        const FVector HipAt=P[Hip]-P0;
        Place(Hip,HipAt,Thigh[J]);
        const FVector KneeAt=HipAt+Thigh[J].RotateVector(P[Knee]-P[Hip]);
        const FQuat Shin=Thigh[J]*Calf[J];
        Place(Knee,KneeAt,Shin);
        // The feet stay flat on the ground whatever the knee does.
        Place(Foot,KneeAt+Shin.RotateVector(P[Foot]-P[Knee]),
              Kind==Lying?Shin*R(-70.,0,0):FQuat::Identity);
    }
    if (auto* Bottle=Bottles[Index])
    {
        if (Kind==Lying)
            Bottle->SetWorldLocationAndRotation(Ground+Facing.RotateVector(FVector(-30.,62.,3.5)),
                                                Facing*R(-90.,40.,0));
        else
            Bottle->SetWorldLocationAndRotation(Pelvis+Root.RotateVector(Hand*S),
                                                Root*HandQ*R(180.,0,0));
    }
}

void ADniproPawn::UpdateNineties(double Dt)
{
    using namespace Drunks;
    if (!City || Drunks.Num()!=Slots) return;
    const auto& Sites=City->DumpSites();
    const FVector Here=DniproSpace::Location(State.Sim.x,State.Sim.y);
    const FVector2D Flat(Here.X,Here.Y);
    NinetiesTimer-=Dt;
    if (NinetiesTimer<=0.)
    {
        NinetiesTimer=.7;
        TArray<int32> Near;
        if (!State.Studio)
            for (int32 I=0;I<Sites.Num();++I)
                if (FVector2D::DistSquared(Sites[I].At,Flat)<12000.*12000.) Near.Add(I);
        Near.Sort([&](int32 A,int32 B){
            return FVector2D::DistSquared(Sites[A].At,Flat)<FVector2D::DistSquared(Sites[B].At,Flat);
        });
        TArray<FVector> Spots;
        for (int32 K=0;K<Near.Num() && K<4;++K)
        {
            const auto& Site=Sites[Near[K]];
            Spots.Add(FVector(Site.At.X,Site.At.Y,City->GroundAt(Site.At)));
        }
        if (auto* Air=FindComponentByClass<UAirLife>()) Air->SetFeeders(Spots);
        for (int32 I=0;I<Slots;++I)
        {
            const int32 Site=I/PerSite<Near.Num()?Near[I/PerSite]:INDEX_NONE;
            if (Site==DrunkSite[I]) continue;
            DrunkSite[I]=Site;
            int32 Kind=Absent;
            FVector2D Local=FVector2D::ZeroVector;
            double Turn=0.;
            if (Site!=INDEX_NONE)
            {
                const auto& Spot=Sites[Site];
                switch (I%PerSite)
                {
                case 0: Kind=Standing; Local=FVector2D(-330.,40.); Turn=.0; break;
                case 1:
                    if (Spot.Fire) { Kind=Sitting; Local=FVector2D(300.,-125.); Turn=UE_DOUBLE_HALF_PI; }
                    else { Kind=Standing; Local=FVector2D(-235.,105.); Turn=UE_DOUBLE_PI*.86; }
                    break;
                default:
                    Kind=Spot.Seed%3==0?Absent:Spot.Seed%3==1?Lying:Sitting;
                    Local=Kind==Lying?FVector2D(140.,390.):FVector2D(-40.,-118.);
                    Turn=Kind==Lying?1.2:-UE_DOUBLE_HALF_PI;
                }
                const double C=std::cos(Spot.Yaw),Sn=std::sin(Spot.Yaw);
                const FVector2D At=Spot.At+FVector2D(Local.X*C-Local.Y*Sn,Local.X*Sn+Local.Y*C);
                DrunkSpot[I]=FVector(At.X,At.Y,City->GroundAt(At));
                Drunks[I].Heading=Spot.Yaw+Turn;
            }
            DrunkKind[I]=Kind;
            StreetLife::Show(Drunks[I],Kind!=Absent);
            if (Bottles[I]) Bottles[I]->SetVisibility(Kind!=Absent);
        }
        // Burning drums smoke from far away, so collect them on the same beat.
        Fires.Reset();
        for (const int32 I:Near)
            if (Sites[I].Fire)
            {
                const auto& Spot=Sites[I];
                const FVector2D At=Spot.At+FVector2D(std::cos(Spot.Yaw),std::sin(Spot.Yaw))*300.;
                Fires.Add(FVector(At.X,At.Y,City->GroundAt(At)+90.));
            }
    }
    for (const FVector& Top:Fires) Effects->Smolder(Top,float(Dt),Fires.Num()>1?.7f:1.f);
    for (int32 I=0;I<Slots;++I)
        if (DrunkKind[I]!=Absent) PoseDrunk(I,Elapsed);
}
