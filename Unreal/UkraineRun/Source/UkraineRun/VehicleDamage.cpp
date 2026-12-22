#include "DniproPawn.h"
#include "ArcadeFX.h"
#include "DniproDistrict.h"
#include "Materials/MaterialInterface.h"

// Store untouched sections only on vehicles that have been driven or struck.
// Vehicles and Homes share component pointers, so restoring the pose alone
// cannot repair a crushed panel or remove a wheel component.
struct FDniproPanels
{
    TArray<FProcMeshSection> Original;
    UProceduralMeshComponent* Wheels[4]={};
    FVector Hubs[4]={};
    bool Refined=false;
};

namespace DniproCrash
{
using Vec=FVector2D;
using Rules=Dnipro::RoadRules;
static Vec Forward(double Yaw){return {std::sin(Yaw),std::cos(Yaw)};}
static Vec Right(const Vec& F){return {F.Y,-F.X};}
static double Dot(const Vec& A,const Vec& B){return Vec::DotProduct(A,B);}
static double Mass(const FDniproVehicle& V)
{
    return V.Length>9.?28.:V.Length>6.?6.5:V.Length>5.?2.1:V.Length<2.?.19:V.Length<4.?.83:1.06;
}

static void Archive(FDniproVehicle& V)
{
    if (V.Panels) return;
    V.Panels=MakeShared<FDniproPanels>();
    auto& P=*V.Panels;
    for (int32 I=0;I<V.Body->GetNumSections();++I) P.Original.Add(*V.Body->GetProcMeshSection(I));
    auto NewWheel=[&V]()
    {
        auto* Wheel=NewObject<UProceduralMeshComponent>(V.Body->GetOwner(),NAME_None,RF_Transient);
        Wheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Wheel->SetCanEverAffectNavigation(false);
        Wheel->SetGenerateOverlapEvents(false);
        return Wheel;
    };
    // Ready-made cars: import_cars.py put each wheel's triangles at the end
    // of their sections and listed the runs in fleet.json.
    if (!V.WheelSpans.IsEmpty())
    {
        for (const auto& S:V.WheelSpans)
            if (S.X<0 || S.X>3 || !P.Original.IsValidIndex(S.Y) || S.Z<0 || S.W<3 ||
                S.Z+S.W>P.Original[S.Y].ProcVertexBuffer.Num() ||
                P.Original[S.Y].ProcIndexBuffer.Num()!=P.Original[S.Y].ProcVertexBuffer.Num()) return;
        TArray<int32> Keep;
        Keep.Init(MAX_int32,P.Original.Num());
        for (int32 K=0;K<4;++K)
        {
            auto* Wheel=NewWheel();
            int32 Section=0;
            for (const auto& S:V.WheelSpans)
            {
                if (S.X!=K) continue;
                FProcMeshSection Part;
                Part.ProcVertexBuffer.Append(P.Original[S.Y].ProcVertexBuffer.GetData()+S.Z,S.W);
                for (auto& Vertex:Part.ProcVertexBuffer)
                {
                    Vertex.Position-=V.WheelHubs[K];
                    Part.SectionLocalBox+=Vertex.Position;
                    Part.ProcIndexBuffer.Add(Part.ProcIndexBuffer.Num());
                }
                Wheel->SetProcMeshSection(Section,Part);
                Wheel->SetMaterial(Section++,V.Body->GetMaterial(S.Y));
                Keep[S.Y]=FMath::Min(Keep[S.Y],S.Z);
            }
            Wheel->RegisterComponent();
            P.Wheels[K]=Wheel;
            P.Hubs[K]=V.WheelHubs[K];
        }
        for (int32 I=0;I<P.Original.Num();++I)
        {
            if (Keep[I]==MAX_int32) continue;
            auto Body=P.Original[I];
            Body.ProcVertexBuffer.SetNum(Keep[I]);
            Body.ProcIndexBuffer.SetNum(Keep[I]);
            Body.SectionLocalBox.Init();
            for (const auto& Vertex:Body.ProcVertexBuffer) Body.SectionLocalBox+=Vertex.Position;
            Body.bSectionVisible=Keep[I]>0;
            V.Body->SetProcMeshSection(I,Body);
        }
        return;
    }
    if (V.Length<3. || V.Length>6. || P.Original.Num()!=1) return;

    // parking.js appends four identical tyre batches after the body. Confirm
    // the topology and positions before detaching them from the chassis.
    constexpr int32 PerTyre=1244*3;  // car_detail.py WHEEL_TRIS
    const auto& Source=P.Original[0].ProcVertexBuffer;
    const int32 Prefix=Source.Num()-4*PerTyre;
    if (Prefix<3 || P.Original[0].ProcIndexBuffer.Num()!=Source.Num()) return;
    for (int32 I=0;I<4;++I)
    {
        FBox Box(ForceInit);
        for (int32 K=0;K<PerTyre;++K) Box+=Source[Prefix+I*PerTyre+K].Position;
        P.Hubs[I]=Box.GetCenter();
        if (Box.Min.Z<-.1 || Box.Min.Z>.1 || Box.Max.Z<50 || Box.Max.Z>74 ||
            Box.GetSize().Y>30 || P.Hubs[I].X*(I<2?1.:-1.)<80 ||
            P.Hubs[I].Y*(I%2?1.:-1.)<60) return;
    }
    for (int32 I=0;I<4;++I)
    {
        auto* Wheel=NewWheel();
        FProcMeshSection Part;
        Part.ProcVertexBuffer.Append(Source.GetData()+Prefix+I*PerTyre,PerTyre);
        for (auto& Vertex:Part.ProcVertexBuffer)
        {
            Vertex.Position-=P.Hubs[I];
            Part.SectionLocalBox+=Vertex.Position;
            Part.ProcIndexBuffer.Add(Part.ProcIndexBuffer.Num());
        }
        Wheel->SetProcMeshSection(0,Part);
        Wheel->SetMaterial(0,V.Body->GetMaterial(0));
        Wheel->RegisterComponent();
        P.Wheels[I]=Wheel;
    }
    auto Body=P.Original[0];
    Body.ProcVertexBuffer.SetNum(Prefix);
    Body.ProcIndexBuffer.SetNum(Prefix);
    V.Body->SetProcMeshSection(0,Body);
}

static void Restore(FDniproVehicle& V)
{
    if (V.Panels)
    {
        for (auto* Wheel:V.Panels->Wheels) if (IsValid(Wheel)) Wheel->DestroyComponent();
        for (int32 I=0;I<V.Panels->Original.Num();++I) V.Body->SetProcMeshSection(I,V.Panels->Original[I]);
        V.Panels.Reset();
    }
    V.Damage=V.ImpactWait=V.Spin=V.Roll=V.Pitch=V.PitchRate=V.RollRate=0;
    V.VentDelay=V.BrakeTime=0.;
    V.Velocity=Vec::ZeroVector;
}

// The original metal panels sometimes span an entire car in two triangles.
// Bisect their longest edges once, before the first impact, so a local dent
// need not move a whole door. Midpoints match across neighbouring triangles.
static void Split(FProcMeshSection& Out,const FProcMeshVertex& A,const FProcMeshVertex& B,
                  const FProcMeshVertex& C,int32 Depth=0)
{
    const double AB=(A.Position-B.Position).SizeSquared();
    const double BC=(B.Position-C.Position).SizeSquared();
    const double CA=(C.Position-A.Position).SizeSquared();
    if (Depth>=10 || FMath::Max3(AB,BC,CA)<32.*32.)
    {
        for (const auto* V:{&A,&B,&C}) Out.ProcIndexBuffer.Add(Out.ProcVertexBuffer.Add(*V));
        return;
    }
    if (BC>AB && BC>=CA) { Split(Out,B,C,A,Depth); return; }
    if (CA>AB && CA>=BC) { Split(Out,C,A,B,Depth); return; }
    auto M=A;
    M.Position=.5*(A.Position+B.Position);
    M.UV0=.5*(A.UV0+B.UV0);
    M.Normal=(A.Normal+B.Normal).GetSafeNormal();
    Split(Out,A,M,C,Depth+1);
    Split(Out,M,B,C,Depth+1);
}

static void Crush(FDniproVehicle& V,const Vec& Point,const Vec& Toward,double Severity)
{
    if (V.Length<2. || Severity<.055 || V.Damage>=1.) return;
    Archive(V);
    const Vec Axis=Forward(V.Heading),Side=Right(Axis);
    const FVector Normal(Dot(Toward,Axis),Dot(Toward,Side),0.);
    const FVector Hit(Dot(Point-V.Position,Axis)*100.,Dot(Point-V.Position,Side)*100.,61.);
    const double Strain=FMath::Min(Severity,1.12-V.Damage);
    const double Radius=83.+98.*Strain;
    const double Depth=Strain*(V.Length>6.?30.:63.);
    V.Damage=FMath::Min(1.,V.Damage+.56*Severity);
    for (int32 I=0;I<V.Body->GetNumSections();++I)
    {
        const auto& Source=*V.Body->GetProcMeshSection(I);
        FProcMeshSection Section;
        if (!V.Panels->Refined && V.Length<6.)
        {
            const auto& Buffer=Source.ProcVertexBuffer;
            for (int32 K=0;K+2<Buffer.Num();K+=3) Split(Section,Buffer[K],Buffer[K+1],Buffer[K+2]);
        }
        else Section=Source;
        Section.SectionLocalBox.Init();
        auto& Vertices=Section.ProcVertexBuffer;
        for (auto& Vertex:Vertices)
        {
            auto& P=Vertex.Position;
            FVector D=P-Hit;
            D.Z*=1.36;
            const double U=FMath::Clamp(1.-D.SizeSquared()/(Radius*Radius),0.,1.);
            const double Bend=U*U*(3.-2.*U);
            if (Bend>0.)
            {
                const double Fold=std::sin(.18*P.Z+.043*P.X+.059*P.Y);
                const double Edge=FMath::Clamp((P.Z-58.)*.014,-.12,.38);
                P-=Normal*(Depth*Bend*(.91+.13*Fold));
                P.Z=FMath::Max(0.,P.Z+Depth*Bend*(Edge+.18*Fold));
                const double Wear=FMath::Clamp(Bend*(.36+Strain*.74),0.,1.);
                const uint8 Metal=Fold<-.54?72:11;
                auto Mix=[Wear,Metal](uint8 Base){return uint8(Base*(1.-Wear)+Metal*Wear);};
                auto& C=Vertex.Color;
                C=FColor(Mix(C.R),Mix(C.G),Mix(C.B),C.A);
            }
            Section.SectionLocalBox+=P;
        }
        for (int32 K=0;K+2<Vertices.Num();K+=3)
        {
            const FVector A=Vertices[K+1].Position-Vertices[K].Position;
            const FVector B=Vertices[K+2].Position-Vertices[K].Position;
            FVector N=FVector::CrossProduct(B,A).GetSafeNormal();
            if (N.IsNearlyZero()) continue;
            if (FVector::DotProduct(N,Vertices[K].Normal)<0.) N=-N;
            for (int32 J=0;J<3;++J) Vertices[K+J].Normal=N;
        }
        V.Body->SetProcMeshSection(I,Section);
    }
    V.Panels->Refined=true;
}

struct FImpact
{
    FDniproVehicle* Other=nullptr;
    Vec Point=Vec::ZeroVector,Normal=Vec::ZeroVector,Velocity=Vec::ZeroVector;
    double Closing=0.;
};

static Vec BoxContact(const FDniproVehicle& V,const Vec& Sample)
{
    const Vec Axis=Forward(V.Heading),Side=Right(Axis),D=Sample-V.Position;
    return V.Position+Axis*FMath::Clamp(Dot(D,Axis),-.5*V.Length,.5*V.Length)
        +Side*FMath::Clamp(Dot(D,Side),-.5*V.Width,.5*V.Width);
}

// Probe a thin ring at the nearest obstruction. A glancing scrape should use
// the velocity across the wall, not absorb the vehicle's whole forward speed.
template<class Predicate>
static Vec SurfaceNormal(const Vec& P,double Radius,Predicate&& Blocked)
{
    double Low=0.,High=Radius;
    for (int32 K=0;K<6;++K)
    {
        const double R=.5*(Low+High);
        if (Blocked(P,R)) High=R; else Low=R;
    }
    Vec Out=Vec::ZeroVector;
    for (int32 K=0;K<20;++K)
    {
        const Vec Dir=Forward(K*UE_PI/10.);
        if (Blocked(P+Dir*.09,High)) Out+=Dir;
    }
    return Out.GetSafeNormal();
}

static void Shock(FDniproVehicle& V,const Vec& Point,const Vec& Change,double Weight)
{
    const Vec Axis=Forward(V.Heading);
    V.PitchRate+=FMath::Clamp(Dot(Change,Axis)*6.2,-105.,105.);
    V.RollRate+=FMath::Clamp(Dot(Change,Right(Axis))*7.5,-110.,110.);
    const double Torque=Dot(Right(Point-V.Position),Change);
    V.Spin=FMath::Clamp(V.Spin+Torque*Weight,-1.85,1.85);
    V.ImpactWait=.24;
}

static void Spring(double& Angle,double& Rate,double Target,double Dt)
{
    // Exact underdamped response to a constant load over this frame.
    const double A=Angle-Target,B=(Rate+6.*A)/10.;
    const double C=std::cos(10.*Dt),S=std::sin(10.*Dt),Decay=std::exp(-6.*Dt);
    const double D=(A*C+B*S)*Decay;
    Angle=Target+D;
    Rate=10.*Decay*(B*C-A*S)-6.*D;
}
}

void ADniproPawn::ResetVehicleDamage()
{
    for (auto& V:Vehicles) DniproCrash::Restore(V);
    for (auto& Line:Traffic) DniproCrash::Restore(Line.Vehicle);
    State.Sim.damage=0.;
    Shake=0.;
}

void ADniproPawn::PoseVehicles(double Delta)
{
    using namespace DniproCrash;
    auto& Sim=State.Sim;
    Sim.damage=Active>0?Vehicles[Active].Damage:0.;
    for (int32 I=1;I<Vehicles.Num();++I)
    {
        auto& V=Vehicles[I];
        if (!V.Panels && Active!=I) continue;
        Archive(V);
        const bool Driver=Active==I;
        const Vec Axis=Forward(V.Heading);
        const double Speed=Driver?Sim.speed:Dot(V.Velocity,Axis);
        const double Accel=Delta>.0001?FMath::Clamp((Speed-V.LastSpeed)/Delta,-13.,9.):0.;
        V.LastSpeed=Speed;
        const double Lean=Driver?Sim.steer*FMath::Min(3.8,Speed*Speed*.038):0.;
        Spring(V.Pitch,V.PitchRate,.142*Accel,Delta);
        Spring(V.Roll,V.RollRate,-Lean,Delta);
        const FVector Base=DniproSpace::Location(V.Position.X,V.Position.Y,V.Height);
        const double YawDeg=FMath::RadiansToDegrees(V.Heading);
        const FRotator Attitude(V.Pitch,YawDeg,V.Roll);
        if (V.Damage>.32 && (V.Position-Vec(Sim.x,Sim.y)).SizeSquared()<65.*65.)
        {
            // A badly smashed engine smokes; a wreck burns (Niagara, kept
            // while the car is near).
            if (V.Damage>.55)
                Effects->Keep(1000+I,0,Base+Attitude.RotateVector(FVector(V.Length*36.,0.,104.)),float(.35+.7*V.Damage));
            if (V.Damage>.9)
                Effects->Keep(2000+I,1,Base+Attitude.RotateVector(FVector(V.Length*34.,0.,88.)),.8f);
            V.VentDelay-=Delta;
            if (V.VentDelay<=0.)
            {
                const float Wear=float((V.Damage-.32)/.68);
                const FVector Vent=Base+Attitude.RotateVector(FVector(V.Length*32.,21.,92.));
                Effects->Steam(Vent,FVector(Axis.Y,Axis.X,0.)*(-12.*Speed),Wear);
                V.VentDelay=.117-.069*Wear;
            }
        }
        // Rotate the sprung body about the axle plane. The four unsprung
        // wheels keep their own positions and turn with road speed.
        const FVector Pivot(0.,0.,38.);
        V.Body->SetWorldLocationAndRotation(Base+Pivot-Attitude.RotateVector(Pivot),Attitude);
        if (!V.Panels->Wheels[0]) continue;
        V.WheelAngle=std::remainder(V.WheelAngle+100.*Speed*Delta/V.Panels->Hubs[0].Z,2.*UE_PI);
        const FQuat Bearing=FRotator(0.,YawDeg,0.).Quaternion();
        const FQuat Spin(FVector::RightVector,V.WheelAngle);
        for (int32 K=0;K<4;++K)
        {
            const double Steer=K<2 && Driver?Sim.steer*.49/(1.+.006*Speed*Speed):0.;
            auto* Wheel=V.Panels->Wheels[K];
            Wheel->SetVisibility(V.Body->IsVisible());
            Wheel->SetWorldLocationAndRotation(Base+Bearing.RotateVector(V.Panels->Hubs[K]),
                Bearing*FQuat(FVector::UpVector,Steer)*Spin);
        }
        if (Driver && Sim.brake && FMath::Abs(Speed)>7.)
        {
            const FVector Travel(Axis.Y,Axis.X,0.);
            for (int32 K=2;K<4;++K)
            {
                const FVector Tyre=Base+Bearing.RotateVector(V.Panels->Hubs[K]);
                Effects->TireTrail(FVector(Tyre.X,Tyre.Y,Base.Z),Travel*(100.*Speed),
                    .47f,false,float(.48*Delta),Travel);
            }
        }
    }
}

float ADniproPawn::DriveWithDamage(double Delta,Dnipro::Input Keys)
{
    using namespace DniproCrash;
    auto& Sim=State.Sim;
    if (Delta<=0.) return 0.f;
    Delta=FMath::Min(Delta,.12);
    auto FrameClear=[this](int32 Index,const Vec& Pos,double Angle)
    {
        const auto& Car=Vehicles[Index];
        return Rules::hullClear(Pos.X,Pos.Y,Angle,Car.Width,Car.Length,
            [this,Index](double X,double Y,double R){return Busy(X,Y,R,Index);});
    };

    // Resolve the short slide and spin left by the last hit independently
    // from the driven wheels. Use substeps so a shove cannot cross a wall.
    for (int32 I=0;I<Vehicles.Num();++I)
    {
        auto& V=Vehicles[I];
        V.ImpactWait=FMath::Max(0.,V.ImpactWait-Delta);
        if (I==0 || (V.Velocity.IsNearlyZero() && FMath::Abs(V.Spin)<.001)) continue;
        const int32 Steps=FMath::CeilToInt(Delta*80.);
        const double Dt=Delta/Steps;
        for (int32 J=0;J<Steps;++J)
        {
            const Vec Next=V.Position+V.Velocity*Dt;
            if (FrameClear(I,Next,V.Heading)) V.Position=Next;
            else V.Velocity*= -.12;
            const double Yaw=V.Heading+V.Spin*Dt;
            if (FrameClear(I,V.Position,Yaw)) V.Heading=Yaw;
            else V.Spin*= -.16;
            V.Spin*=std::exp(-3.65*Dt);
            const double Speed=V.Velocity.Size();
            if (Speed>0.) V.Velocity*=FMath::Max(0.,1.-Dt*(.52+5.2/Speed));
        }
        if (I==Active)
        {
            Sim.x=V.Position.X;
            Sim.y=V.Position.Y;
            Sim.yaw=V.Heading;
        }
    }
    if (Active<0)
    {
        Sim.step(Delta,Keys,[this](double X,double Y,double){return !Busy(X,Y,.29,-1);});
        return 0.f;
    }

    auto& Car=Vehicles[Active];
    Sim.damage=Car.Damage;
    Car.WallHit=false;
    FImpact Hit;
    auto Record=[&](FDniproVehicle* Other,const Vec& Point,const Vec& Normal,const Vec& OtherSpeed)
    {
        const Vec Velocity=Forward(Sim.yaw)*Sim.speed+Car.Velocity;
        const double Closing=Dot(Velocity-OtherSpeed,Normal);
        if (Closing>Hit.Closing) Hit={Other,Point,Normal,Velocity,Closing};
    };
    auto Touch=[](const FDniproVehicle& V,const Vec& P,double Radius)
    {
        return Rules::touches(P.X,P.Y,Radius,V.Position.X,V.Position.Y,V.Heading,V.Width,V.Length);
    };
    auto VehicleContact=[&](FDniproVehicle& Other,const Vec& P,const Vec& Speed)
    {
        const Vec Q=BoxContact(Other,P);
        auto N=(Q-P).GetSafeNormal();
        if (N.IsNearlyZero()) N=(Other.Position-P).GetSafeNormal();
        Record(&Other,Q,N,Speed);
    };

    // A bus can hit a stationary vehicle between two input updates. Stop
    // the route clock while obstructed, leaving space for the driver to exit.
    for (auto& Line:Traffic)
    {
        auto& Bus=Line.Vehicle;
        Bus.BrakeTime=FMath::Max(0.,Bus.BrakeTime-Delta);
        if ((Bus.Position-Car.Position).SizeSquared()>225.) continue;
        const bool Free=Rules::hullClear(Sim.x,Sim.y,Sim.yaw,Car.Width,Car.Length,
            [&](double X,double Y,double Radius){
                const Vec P(X,Y);
                if (!Touch(Bus,P,Radius)) return false;
                if (Bus.BrakeTime<=0.) VehicleContact(Bus,P,Forward(Bus.Heading)*Line.Rate);
                return true;
            });
        if (!Free || Bus.BrakeTime>0.)
        {
            Line.Offset-=Delta*Line.Rate;
            Line.Update(Elapsed);
            if (!Free) Bus.BrakeTime=.35;
        }
    }
    auto Obstacle=[&](double X,double Y,double Radius)
    {
        const Vec P(X,Y);
        auto Solid=[this](const Vec& At,double R)
        {
            return Walls.blocked(At.X,At.Y,R)||OccupiedSet(At.X,At.Y,R);
        };
        if (Solid(P,Radius))
        {
            if (FMath::Abs(Sim.speed)>1.55 && Car.ImpactWait<=0.)
            {
                const Vec Normal=SurfaceNormal(P,Radius,Solid);
                Record(nullptr,P+Normal*Radius,Normal,Vec::ZeroVector);
            }
            return true;
        }
        for (auto& V:Vehicles) if (&V!=&Car && Touch(V,P,Radius))
        {
            VehicleContact(V,P,V.Velocity);
            return true;
        }
        for (auto& Line:Traffic) if (Touch(Line.Vehicle,P,Radius))
        {
            VehicleContact(Line.Vehicle,P,Forward(Line.Vehicle.Heading)*
                (Line.Vehicle.BrakeTime>0.?0.:Line.Rate));
            return true;
        }
        return false;
    };
    if (Car.Damage>=.999)
    {
        Keys.throttle=0.;
        Keys.stop=true;
        if (Car.LastSpeed!=0. && FMath::Abs(Sim.speed)<1.)
            Notify(TEXT("Авто не на ходу   •   F  Вийти    R  Відновити"));
    }
    if (Car.BrakeTime>0.)
    {
        Car.BrakeTime=FMath::Max(0.,Car.BrakeTime-Delta);
        Keys.throttle=0.;
        Keys.stop=true;
    }
    Sim.step(Delta,Keys,[&](double X,double Y,double Heading)
    {
        return Active==0?!Obstacle(X,Y,.59):
            Rules::hullClear(X,Y,Heading,Car.Width,Car.Length,Obstacle);
    });
    if (Hit.Closing<1.55 || Car.ImpactWait>0.) return 0.f;

    auto* Other=Hit.Other;
    const double OwnMass=Mass(Car);
    const double Ratio=Other?Mass(*Other)/(OwnMass+Mass(*Other)):1.;
    const double Strength=FMath::Clamp((Hit.Closing-1.2)/17.,.025,1.);
    const double Loss=FMath::Clamp(Strength*(.43+Ratio),.025,1.);
    Car.Position={Sim.x,Sim.y};
    Car.Heading=Sim.yaw;
    Car.Contact=DniproSpace::Location(Hit.Point.X,Hit.Point.Y,.71);
    Car.WallHit=!Other;
    const Vec Change=Hit.Normal*(-1.19*Ratio*Hit.Closing);
    const Vec Axis=Forward(Sim.yaw);
    const Vec After=Hit.Velocity+Change;
    Sim.speed=FMath::Clamp(Dot(After,Axis),-5.9,Sim.car?Sim.carTop:17.4);
    if (Active>0)
    {
        Car.Velocity=Right(Axis)*FMath::Clamp(Dot(After,Right(Axis)),-8.,8.);
        Crush(Car,Hit.Point,Hit.Normal,Loss);
        Sim.damage=Car.Damage;
        Shock(Car,Hit.Point,Change,.105);
    }
    else Car.ImpactWait=.24;
    if (Hit.Closing>6.) Car.BrakeTime=.1+.32*Loss;
    if (Other)
    {
        const Vec Push=Hit.Normal*(1.19*(1.-Ratio)*Hit.Closing);
        Crush(*Other,Hit.Point,-Hit.Normal,Strength*(1.28-Ratio));
        if (Other->Length>6.) Other->BrakeTime=.45+Strength;
        else if (Other->Length>2.)
        {
            Other->Velocity+=Push;
            Shock(*Other,Hit.Point,Push,.155);
        }
    }
    Shake=FMath::Max(Shake,.88*Loss);
    Effects->RubbleImpact(Car.Contact-FVector(0.,0.,51.),float(Strength));
    if (Strength>.34)
    {
        Effects->BreakGlass(Car.Contact+FVector(0.,0.,16.),float(50.+90.*Strength),
            FVector(-Hit.Normal.Y,-Hit.Normal.X,0.));
    }
    UE_LOG(LogTemp,Display,TEXT("DNIPRO_CRASH vehicle=%d target=%s closing=%.1f damage=%.3f other=%.3f"),
        Active,!Other?TEXT("wall"):Other->Length>6.?TEXT("transit"):TEXT("parked"),
        Hit.Closing,Car.Damage,Other?Other->Damage:0.);
    return float(Strength);
}

// A bullet against the fleet and the buses: the ray (world cm) against each
// body's box (its length, width and a height by kind), nearest first. The
// panel it meets takes a small dent.
bool ADniproPawn::ShootVehicles(FVector Eye,FVector Dir,double Range,FVector& HitAt,FVector& HitNormal)
{
    using namespace DniproCrash;
    // Map metres: east, north, up.
    const FVector O(Eye.Y*.01+1120.,Eye.X*.01+1120.,Eye.Z*.01),D(Dir.Y,Dir.X,Dir.Z);
    double Best=Range*.01;
    FDniproVehicle* Hit=nullptr;
    FVector Normal=FVector::ZeroVector;
    auto Test=[&](FDniproVehicle& V)
    {
        if (V.Length<1.) return;
        const Vec Axis=Forward(V.Heading),Side=Right(Axis);
        const double Tall=V.Length>6.?3.1:V.Length<2.?1.15:1.48;
        const Vec Rel=Vec(O.X,O.Y)-V.Position;
        const double P[3]={Dot(Rel,Axis),Dot(Rel,Side),O.Z};
        const double Q[3]={Dot(Vec(D.X,D.Y),Axis),Dot(Vec(D.X,D.Y),Side),D.Z};
        const double Lo[3]={-V.Length*.5,-V.Width*.5,V.Height-.05},Hi[3]={V.Length*.5,V.Width*.5,V.Height+Tall};
        double Enter=0.,Leave=Best;
        int32 Face=-1;
        double Sign=0.;
        for (int32 K=0;K<3;++K)
        {
            if (FMath::Abs(Q[K])<1e-6)
            {
                if (P[K]<Lo[K] || P[K]>Hi[K]) return;
                continue;
            }
            double A=(Lo[K]-P[K])/Q[K],B=(Hi[K]-P[K])/Q[K];
            double S=-1.;
            if (A>B) { std::swap(A,B); S=1.; }
            if (A>Enter) { Enter=A; Face=K; Sign=S; }
            Leave=FMath::Min(Leave,B);
            if (Enter>Leave) return;
        }
        if (Face<0 || Enter<=0. || Enter>=Best) return;
        Best=Enter;
        Hit=&V;
        const Vec Flat=Face==0?Axis*Sign:Face==1?Side*Sign:Vec::ZeroVector;
        Normal=Face==2?FVector(0.,0.,Sign):FVector(Flat.Y,Flat.X,0.);
    };
    for (auto& V:Vehicles) Test(V);
    for (auto& Line:Traffic) Test(Line.Vehicle);
    if (!Hit) return false;
    const FVector Spot=O+D*Best;
    HitAt=DniproSpace::Location(Spot.X,Spot.Y,Spot.Z);
    HitNormal=Normal;
    Crush(*Hit,Vec(Spot.X,Spot.Y),-Vec(D.X,D.Y).GetSafeNormal(),.06);
    return true;
}
