#include "AirLife.h"

#include "DniproDistrict.h"
#include "Dom/JsonObject.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInterface.h"
#include "ProceduralMeshComponent.h"
#include <cmath>

namespace DniproAir
{
constexpr int32 Roofs = 0, Shore = 1, Verge = 2, Feeders = 3;
constexpr double Tau = 6.283185307179586;

static double Ease(double X)
{
    X = FMath::Clamp(X, 0., 1.);
    return X * X * (3. - 2. * X);
}

static FColor Paint(uint32 C)
{
    const FColor RGB(uint8(C >> 16), uint8(C >> 8), uint8(C), 255);
    return FLinearColor::FromSRGBColor(RGB).ToFColor(false);
}

// All facets have independent normals. Their indices stay constant even
// when a new flock takes the place of one that went out of range.
struct FBatch
{
    TArray<FVector> P, N;
    TArray<FColor> C;
    TArray<int32> I;
    TArray<FProcMeshTangent> Tangents;

    void Reset()
    {
        P.Reset();
        N.Reset();
        C.Reset();
        Tangents.Reset();
    }

    void Face(const FVector& A, const FVector& B, const FVector& D, FColor Color)
    {
        const FVector Normal = FVector::CrossProduct(D-A, B-A).GetSafeNormal(1.e-16);
        const FProcMeshTangent Tangent((B-A).GetSafeNormal(1.e-16), false);
        P.Add(A);
        P.Add(B);
        P.Add(D);
        for (int32 J = 0; J < 3; ++J)
        {
            N.Add(Normal);
            C.Add(Color);
            Tangents.Add(Tangent);
        }
    }

    void Quad(const FVector& A, const FVector& B, const FVector& D, const FVector& E, FColor Color)
    {
        Face(A,B,D,Color);
        Face(A,D,E,Color);
    }

    void Submit(UProceduralMeshComponent* Mesh)
    {
        if (P.IsEmpty())
        {
            if (Mesh->IsVisible()) Mesh->SetVisibility(false);
            return;
        }
        if (I.Num() != P.Num())
        {
            I.SetNumUninitialized(P.Num());
            for (int32 J = 0; J < I.Num(); ++J) I[J] = J;
            Mesh->CreateMeshSection(0, P, I, N, {}, C, Tangents, false);
        }
        else Mesh->UpdateMeshSection(0, P, N, {}, C, Tangents);
        if (!Mesh->IsVisible()) Mesh->SetVisibility(true);
    }
};

struct FFrame
{
    FVector Center, X, Y, Z;

    FFrame(const FVector& At, const FVector& Velocity, double Bank, double Scale)
        : Center(At)
    {
        const FVector Front = Velocity.GetSafeNormal(1.e-8, FVector::ForwardVector);
        const FVector Side = FVector::CrossProduct(FVector::UpVector, Front)
            .GetSafeNormal(1.e-8, FVector::RightVector);
        const FVector Up = FVector::CrossProduct(Front, Side);
        X = Scale * Front;
        Y = Scale * (Side * std::cos(Bank) + Up * std::sin(Bank));
        Z = Scale * (Up * std::cos(Bank) - Side * std::sin(Bank));
    }

    FVector operator()(double U, double V, double W) const
    {
        return Center + X * U + Y * V + Z * W;
    }
};

// A tapered breast and raised neck. Coordinates are relative to half-span.
static void Body(FBatch& Mesh, const FFrame& B, FColor Back, FColor Belly,
                 FColor Head, FColor Bill)
{
    struct FRing { double X, Z, Radius; };
    constexpr FRing Form[] = {{-.29, .017, .018}, {-.04, 0., .092},
                             {.126, .006, .085}, {.189, .066, .069}, {.252, .066, .038}};
    FVector Ring[2][6];
    for (int32 I = 0; I < 5; ++I)
    {
        const FRing& F = Form[I];
        auto& Current = Ring[I % 2];
        const auto& Last = Ring[1 - I % 2];
        for (int32 J = 0; J < 6; ++J)
        {
            const double Angle = J * Tau / 6.;
            Current[J] = B(F.X, F.Radius * std::cos(Angle), F.Z + 1.08 * F.Radius * std::sin(Angle));
        }
        if (I == 0) continue;
        for (int32 J = 0; J < 6; ++J)
        {
            const int32 K = (J + 1) % 6;
            Mesh.Quad(Last[J], Current[J], Current[K], Last[K], I == 4 ? Head : J < 3 ? Back : Belly);
            if (I == 4) Mesh.Face(Current[J], B(.34,0.,.046), Current[K], Bill);
        }
    }
    for (double S : {-1.,1.})
    {
        Mesh.Face(B(.203,.064*S,.093), B(.218,.064*S,.076),
                  B(.190,.071*S,.071), Paint(0x15191d));
    }
}

enum class EBird { Dove, Gull, Swallow, Crow };

static void Bird(FBatch& Mesh, EBird Kind, const FFrame& B, double T, double Seed)
{
    const bool Gull = Kind == EBird::Gull;
    const bool Swift = Kind == EBird::Swallow;
    const bool Crow = Kind == EBird::Crow;
    // The hooded crow: grey mantle and belly, black head, wings and tail.
    const FColor Dark = Paint(Crow ? 0x111113 : Swift ? 0x172638 : 0x333944);
    const FColor Mantle = Paint(Crow ? 0x18181a : Gull ? 0xbac6cc : Swift ? 0x23394f : 0x89939f);
    const FColor Belly = Paint(Crow ? 0x8c8c8a : Gull ? 0xfffdf2 : Swift ? 0xeaddbf : 0x9da6af);
    Body(Mesh,B,Crow ? Belly : Mantle,Belly, Crow ? Dark : Gull ? Belly : Swift ? Dark : Paint(0x465762),
         Gull ? Paint(0xf2a430) : Crow ? Dark : Paint(0x39363a));

    // The distal wing trails the shoulder in the upstroke. Each individual
    // alternates a short burst of beats and a banked glide.
    const double Beats = (Gull ? 3.05 : Swift ? 6.8 : Crow ? 3.7 : 5.0) + .21 * std::sin(Seed);
    const double Phase = Tau * Beats * T + Seed + .54 * std::sin(2.37*T + Seed);
    const double Effort = Ease(.33 + 1.15*std::sin(T*(Gull ? 1.28 : 2.0) + Seed)
                              + .23*std::sin(T*3.35 + 1.8*Seed));
    const double Elbow = .135 + Effort * .82 * std::sin(Phase);
    const double Tip = -.10 + Effort * 1.12 * std::sin(Phase - .74);
    const double Flex = .09 * Effort * (1. + std::cos(Phase));
    const double Fan = (Swift ? .143 : .112) + .03 * std::sin(1.7*T + Seed);
    for (double S : {-1.,1.})
    {
        const auto Wing = [&](double X, double D, double Camber = 0.)
        {
            const double Arm = FMath::Min(D,.46);
            const double Hand = FMath::Max(D-.46,0.);
            return B(X - Flex*Hand, S*(Arm * std::cos(Elbow) + Hand * std::cos(Tip)),
                     .018 + Arm * std::sin(Elbow) + Hand * std::sin(Tip) + Camber);
        };
        const FVector Root = Wing(.095,.038), Rear = Wing(-.17,.038);
        const FVector Wrist = Wing(.188,.46,.018), Inner = Wing(-.094,.46);
        const FVector Knuckle = Wing(Swift ? .064 : .12,.72,.014);
        const FVector Coverts = Wing(Swift ? -.181 : -.116,.72);
        Mesh.Quad(Root,Wrist,Inner,Rear,Mantle);
        Mesh.Quad(Wrist,Knuckle,Coverts,Inner,Mantle);
        // Tapered primaries and pale trailing edge of the gull.
        Mesh.Quad(Rear,Inner,Wing(-.159,.47,-.018),Wing(-.238,.11,-.016),
                  Gull ? Belly : Dark);
        Mesh.Quad(Inner,Coverts,Wing(-.194,.69,-.02),Wing(-.159,.47,-.018),
                  Gull ? Belly : Dark);
        const FVector Outer = Wing(Swift ? -.326 : -.082,1.,-.036);
        Mesh.Face(Knuckle,Outer,Coverts,Dark);
        Mesh.Face(Coverts,Outer,Wing(Swift ? -.242 : -.157,.944,-.064),Dark);
        Mesh.Face(Coverts,Wing(Swift ? -.242 : -.157,.944,-.064),Wing(-.2,.84,-.062),Dark);
        if (Gull)
            Mesh.Face(Wing(-.054,.93,-.018), Wing(-.086,.98,-.028), Wing(-.013,.91,-.021), Belly);
        const FVector T1 = B(-.185,0.,.02), T2 = B(-.19,S*.052,.018);
        const FVector End = B(Swift ? -.59 : -.438,S*Fan,.035);
        Mesh.Quad(T1,T2,End,B(Swift ? -.322 : -.46,0.,.026),Gull ? Belly : Dark);
    }
}

// Stable coordinates prevent the flocks from following a car or the camera.
// Bank follows signed curvature and lift follows the vertical flight path.
template<class FPath>
static void Fly(FBatch& Mesh, EBird Kind, double Span, double T, double Seed, FPath Position)
{
    const FVector At = Position(T), Ahead = Position(T+.075), Behind = Position(T-.075);
    const FVector V = Ahead - Behind;
    const double Turn = FVector::CrossProduct((At-Behind).GetSafeNormal(),(Ahead-At).GetSafeNormal()).Z;
    const double Bank = FMath::Clamp(-13.*Turn,-.84,.84);
    Bird(Mesh, Kind, FFrame(At,V,Bank,Span*.5), T, Seed);
}

static void ShoreBirds(FBatch& Mesh, double T, const FVector& Coast, const FVector& Along)
{
    // Offset from the west bank toward open water. X runs along the shore.
    const FVector Offshore(-Along.Y,Along.X,0.);
    for (int32 J = 0; J < 7; ++J)
    {
        const bool Low = J >= 3;
        const double Seed = 1.73 * J;
        const double Offset = Low ? 7.5 + .63*(J-3) : 13.7 + 1.9*J;
        Fly(Mesh, Low ? EBird::Swallow : EBird::Gull, Low ? 36. : 122., T, Seed, [&](double Time)
        {
            // Travel through the narrow ends of the ellipse faster to
            // keep airspeed, then climb slightly over the wooden jetty.
            const double Cycle = Low ? Time*.57 + .42*J : Time*.276 + .39*J + 1.81;
            const double A = Cycle - .19*std::sin(2.*Cycle);
            const double U = (Low ? 17. : 31.)*std::sin(A) + (Low ? .54 : 1.42)*std::sin(.87*Time+Seed);
            const double V = Offset + (Low ? 5.8 : 11.2)*std::cos(A)
                               + (Low ? .48 : .93)*std::sin(2.1*A + Seed);
            const double Pier = (U-15.4)/3.8;
            const double H = Low ? 1.87 + .74*std::sin(A*2.+Seed) + .35*std::sin(A*4.2) + .86*std::exp(-Pier*Pier)
                                  : 6.5 + 1.4*J + 2.25*std::sin(1.51*A + Seed);
            return Coast + (U*Along + V*Offshore + H*FVector::UpVector)*100.;
        });
    }
}

static void RoofBirds(FBatch& Mesh, const FVector& Here, double T)
{
    // Four nearest cells. Distant silhouettes disappear before their cell
    // leaves the active set, with no per-frame random spawning.
    constexpr double Step = 17200.;
    const int32 CX = FMath::FloorToInt(Here.X/Step), CY = FMath::FloorToInt(Here.Y/Step);
    for (int32 Cell = 0; Cell < 4; ++Cell)
    {
        const int32 X = CX + (Cell & 1), Y = CY + (Cell >> 1);
        const FVector Center(Step*X,Step*Y,0.);
        const double Size = Ease((Step - FVector::Dist2D(Center,Here))/3600.);
        const double Seed = X*13.3 + Y*27.81;
        for (int32 J = 0; J < 3; ++J)
        {
            const double Key = Seed + 2.78*J;
            Fly(Mesh, EBird::Dove, 70.*FMath::Max(Size,.001), T, Key, [&](double Time)
            {
                const double A = Time * (.218 + .03*std::sin(Seed)) + Seed - J*.102;
                const double R = 4450. + 345.*std::sin(Key) + 305.*std::cos(.46*Time + Key);
                return Center + FVector(R*std::cos(A), .79*R*std::sin(A) + 765.*std::sin(1.69*A),
                    3870. + 327.*std::cos(.42*Time+Seed) + 105.*std::sin(.9*Time+Key));
            });
        }
    }
}

static void Butterfly(FBatch& Mesh, const FVector& Patch, double T, double Seed, double Fade)
{
    // Close the wings while perched. The rising spiral changes direction
    // gently by easing the amplitude, without resampling a random waypoint.
    const auto Route = [&](double Time)
    {
        const double A = Time + Seed;
        const double Lift = Ease(.86 + .94 * std::sin(.71*Time + 2.*Seed));
        return Patch + FVector(63.*std::cos(Seed), 63.*std::sin(Seed), 41.)
            + Lift * FVector(75.*std::sin(A) + 27.*std::sin(3.1*A),
                             82.*std::cos(1.13*A) + 16.*std::sin(5.3*A),
                             53. + 28.*std::cos(2.3*A) + 6.*std::sin(6.4*A));
    };
    const FVector P = Route(T);
    const FVector V = Route(T+.045) - Route(T-.045);
    const double Open = Ease(.86 + .94 * std::sin(.71*T + 2.*Seed));
    const double Angle = 1.22 - Open * (.82 + .85*std::sin(52.*T + Seed + std::sin(3.3*T)));
    const FFrame B(P, V + FVector(.11,0.,0.), .37*Open*std::sin(3.*T+Seed), Fade);
    const FColor Edge = Paint(0x352b29), Spot = Paint(0xfff9cf);
    const double Variant = std::sin(Seed);
    const FColor Wing = Paint(Variant < -.4 ? 0xf1e9b0 : Variant > .37 ? 0xe98427 : 0x77b0d0);
    Mesh.Quad(B(-1.12,0.,0.),B(.54,-.15,0.),B(1.05,0.,0.),B(.54,.15,0.),Edge);
    Mesh.Quad(B(-1.12,0.,0.),B(.54,0.,-.13),B(1.05,0.,0.),B(.54,0.,.13),Edge);
    for (double Side : {-1.,1.})
    {
        const auto W = [&](double X, double R)
        {
            return B(X, Side*R*std::cos(Angle), R*std::sin(Angle));
        };
        Mesh.Face(B(.7,0.,.08),B(.84,.07*Side,.08),B(1.73,.47*Side,.36),Edge);
        const FVector Root = W(0.,.07);
        const FVector Tip = W(1.84,2.95);
        const FVector Outer = W(.76,3.41);
        const FVector Back = W(-.49,2.91);
        Mesh.Quad(Root,W(.64,.07),W(1.61,2.21),W(.79,2.79),Wing);
        Mesh.Face(Root,W(.79,2.79),W(-.36,2.49),Wing);
        Mesh.Quad(W(1.61,2.21),Tip,Outer,W(.79,2.79),Edge);
        Mesh.Quad(W(.79,2.79),Outer,Back,W(-.36,2.49),Edge);
        const FVector Normal = (.022*std::cos(Angle))*B.Z - (Side*.022*std::sin(Angle))*B.Y;
        for (double Sign : {-1.,1.})
        {
            const FVector D = Sign*Normal;
            Mesh.Face(W(1.08,2.60)+D,W(1.38,2.59)+D,W(1.04,2.96)+D,Spot);
            Mesh.Face(W(.04,2.4)+D,W(.4,2.41)+D,W(.27,2.07)+D,Edge);
        }
        Mesh.Quad(Root,W(-.43,2.51),W(-1.42,2.23),W(-1.59,1.21),Wing);
        Mesh.Quad(W(-.43,2.51),W(-.63,2.84),W(-1.68,2.44),W(-1.42,2.23),Edge);
        Mesh.Quad(W(-1.42,2.23),W(-1.68,2.44),W(-1.85,1.32),W(-1.59,1.21),Edge);
    }
}

static void Midges(FBatch& Mesh, const FVector& Patch, double T, double Seed, double Fade)
{
    const FVector Center = Patch + FVector(87.*std::sin(Seed) + 17.*std::sin(.77*T),
        87.*std::cos(Seed), 95. + 24.*std::cos(.81*T+Seed));
    const FColor BodyColor = Paint(0x453829), Wing = Paint(0xbbaf89);
    for (int32 J = 0; J < 9; ++J)
    {
        const double A = T + Seed + J*4.41;
        const FVector P = Center + FVector(19.*std::sin(3.15*A)+6.*std::sin(11.*A),
            22.*std::sin(2.61*A)+5.*std::cos(8.8*A), 36.*std::sin(2.05*A)+9.*std::sin(7.1*A));
        const FVector Axis(std::cos(7.*A),std::sin(7.*A),.13);
        const FVector Side(-Axis.Y,Axis.X,0.);
        const FVector H = FVector::UpVector * (.28 * Fade);
        Mesh.Face(P + Axis*(.48*Fade),P - Axis*(.35*Fade),P + H,BodyColor);
        Mesh.Face(P + Side*(.47*Fade),P - Side*(.47*Fade),P + H,Wing);
    }
}
}

namespace DniproAir
{
// A bird on the ground with folded wings: walking, pecking, looking round.
static void GroundBird(FBatch& Mesh, EBird Kind, const FVector& Foot, double Yaw, double Peck, double Scale)
{
    const bool Crow = Kind == EBird::Crow;
    const double Pitch = -.62 * Peck;
    const FVector Front(std::cos(Yaw)*std::cos(Pitch), std::sin(Yaw)*std::cos(Pitch), std::sin(Pitch));
    const FFrame B(Foot + FVector(0.,0.,.21*Scale), Front, 0., Scale);
    const FColor Dark = Paint(Crow ? 0x111113 : 0x333944);
    const FColor Mantle = Paint(Crow ? 0x8c8c8a : 0x89939f);
    const FColor Wing = Paint(Crow ? 0x18181a : 0x7a8390);
    Body(Mesh, B, Mantle, Mantle, Crow ? Dark : Paint(0x465762), Crow ? Dark : Paint(0x39363a));
    for (double S : {-1.,1.})
    {
        Mesh.Quad(B(.13,S*.082,.03), B(.02,S*.05,.1), B(-.31,S*.03,.06), B(-.25,S*.092,.0), Wing);
        Mesh.Face(B(-.25,S*.092,.0), B(-.31,S*.03,.06), B(-.42,S*.02,.03), Dark);
        // Legs: two thin facets from the belly to the ground.
        const FVector Hip = B(.0,S*.035,-.07), Toe = Foot + B.X*.05 + B.Y*(S*.035);
        Mesh.Face(Hip, Hip + B.X*.02, Toe, Paint(Crow ? 0x1a1a1a : 0xb0485a));
    }
    Mesh.Face(B(-.2,.04,.02), B(-.2,-.04,.02), B(-.44,0.,.03), Dark);
}

struct FFlock
{
    FVector Spot = FVector::ZeroVector;
    double Flushed = -1.e9;
    bool Away = false;
};
}

struct FDniproAirData
{
    DniproAir::FBatch Batch[4];
    TArray<DniproAir::FFlock> Flocks;
    TArray<FVector> Plants;
    TArray<int32> Near;
    FVector LastScan = FVector(0.,0.,-1.e6);
    double Time = 0., NextBirdTick = 0.;
    bool Seeded = false;

    bool HasShore = false;
    FVector Coast = FVector::ZeroVector, Along = FVector::ZeroVector;

    void ReadPlants(const FJsonObject& Source)
    {
        const TArray<TSharedPtr<FJsonValue>>* Trees = nullptr;
        if (!Source.TryGetArrayField(TEXT("trees"), Trees)) return;
        for (int32 I = 0; I < Trees->Num(); ++I)
        {
            const auto& R = (*Trees)[I]->AsArray();
            if (R.Num() < 3) continue;
            const double H = R[2]->AsNumber();
            // The district uses vegetation under 3.25 m as shrub cover.
            // A few taller trees also host a patch at the crown's edge.
            if (H >= 3.25 && I%7 != 0) continue;
            const double East = R[0]->AsNumber(), North = R[1]->AsNumber();
            Plants.Add(DniproSpace::Location(East,North));
        }
    }

    void Feeding(const FVector& Here)
    {
        using namespace DniproAir;
        for (int32 F = 0; F < Flocks.Num(); ++F)
        {
            auto& Flock = Flocks[F];
            const double Distance = FVector::Dist2D(Flock.Spot, Here);
            if (!Flock.Away && Distance < 550.)
            {
                Flock.Away = true;
                Flock.Flushed = Time;
            }
            else if (Flock.Away && Time - Flock.Flushed > 24. && Distance > 1700.) Flock.Away = false;
            if (Distance > 5200.) continue;
            const double Seed = Flock.Spot.X * .00113 + Flock.Spot.Y * .00071;
            const FVector Escape = (Flock.Spot - Here).GetSafeNormal2D(1.e-6, FVector::ForwardVector);
            for (int32 J = 0; J < 12; ++J)
            {
                const bool Crow = J < 3;
                const double Key = Seed * 13.7 + J * 2.399;
                const double Angle = Key + .06 * Time * (J % 2 ? 1. : -1.);
                // Off the concrete pad (2.3 m), on the trodden earth around it.
                const double Radius = (Crow ? 420. : 275.) + 165. * (.5 + .5 * std::sin(Key * 3.1));
                FVector At = Flock.Spot + FVector(std::cos(Angle) * Radius, std::sin(Angle) * Radius, 0.);
                At += FVector(30. * std::sin(Time * .31 + Key), 30. * std::cos(Time * .27 + 2. * Key), 0.);
                // Half-span, a little over life size so they read on screen.
                const double Scale = Crow ? 70. : 50.;
                if (!Flock.Away)
                {
                    const double Heading = Angle + 1.57 * (J % 2 ? 1. : -1.) + .6 * std::sin(Time * .4 + Key);
                    const double Cycle = std::fmod(Time * (Crow ? .55 : 1.1) + Key, 1.);
                    const double Peck = Cycle < .22 ? std::sin(Cycle / .22 * UE_DOUBLE_PI) : 0.;
                    GroundBird(Batch[Feeders], Crow ? EBird::Crow : EBird::Dove, At, Heading, Peck, Scale);
                    continue;
                }
                // Off they go: a clatter of wings away from the intruder,
                // climbing over the yard and out of sight in a few seconds.
                const double Delay = .05 * J;
                const double Flight = Time - Flock.Flushed - Delay;
                if (Flight > 9.) continue;
                const FVector Away = (Escape + FVector(std::sin(Key) * .6, std::cos(Key) * .6, 0.)).GetSafeNormal2D();
                if (Flight < 0.)
                {
                    GroundBird(Batch[Feeders], Crow ? EBird::Crow : EBird::Dove, At, std::atan2(Away.Y, Away.X), 0., Scale);
                    continue;
                }
                Fly(Batch[Feeders], Crow ? EBird::Crow : EBird::Dove, Scale * 2., Flight, Key, [&](double T)
                {
                    const double U = FMath::Max(T, 0.);
                    return At + Away * (U * (Crow ? 520. : 680.)) +
                        FVector(0., 0., 22. + FMath::Min(U, 2.4) * 380. + U * 60.) +
                        FVector(-Away.Y, Away.X, 0.) * (160. * std::sin(U * .9 + Key));
                });
            }
        }
    }

    void Insects(const FVector& Here)
    {
        using namespace DniproAir;
        if (FVector::DistSquared(Here,LastScan) > 125.*125.)
        {
            LastScan = Here;
            Near.Reset();
            for (int32 I = 0; I < Plants.Num(); ++I)
                if (FVector::DistSquared2D(Plants[I],Here) < 1820.*1820.) Near.Add(I);
            Near.Sort([&](int32 A, int32 B) {
                return FVector::DistSquared2D(Plants[A],Here) < FVector::DistSquared2D(Plants[B],Here);
            });
        }
        int32 Sites[3], Count = 0;
        for (int32 I : Near)
        {
            const FVector& P = Plants[I];
            const double Distance = FVector::Dist2D(P,Here);
            if (Distance > 1650.) continue;
            bool Crowded = false;
            for (int32 J = 0; J < Count; ++J)
                if (FVector::DistSquared2D(P,Plants[Sites[J]]) < 420.*420.) Crowded = true;
            if (Crowded) continue;
            Sites[Count++] = I;
            const double Seed = I*3.81972;
            const double Fade = FMath::Max(.01,Ease((1650.-Distance)/460.));
            Butterfly(Batch[Verge],P,Time,Seed,Fade);
            if (I % 3 == 1 && Distance < 730.)
                Midges(Batch[Verge],P,Time,Seed,FMath::Max(.01,Ease((730.-Distance)/220.)));
            if (Count == 3) break;
        }
    }
};

UAirLife::UAirLife()
{
    PrimaryComponentTick.bCanEverTick = true;
    PrimaryComponentTick.bStartWithTickEnabled = true;
    PrimaryComponentTick.TickGroup = TG_PostPhysics;
}

void UAirLife::SeedVerges(const FJsonObject& WorldData)
{
    if (!Data) Data = MakeShared<FDniproAirData>();
    Data->Plants.Reset();
    Data->ReadPlants(WorldData);
    if (DniproSpace::Exists(TEXT("Models/beach.json")))
        if (const auto Beach = DniproSpace::Read(TEXT("Models/beach.json"))) Data->ReadPlants(*Beach);
    // Gulls and swallows over the water, along the line of the beach.
    const TSharedPtr<FJsonObject>* City = nullptr;
    const TArray<TSharedPtr<FJsonValue>>* Shore = nullptr;
    Data->HasShore = WorldData.TryGetObjectField(TEXT("city"),City) &&
        (*City)->TryGetArrayField(TEXT("beach"),Shore) && Shore->Num() == 2;
    if (Data->HasShore)
    {
        const auto At = [&](int32 I)
        {
            const auto& P = (*Shore)[I]->AsArray();
            return DniproSpace::Location(P[0]->AsNumber(),P[1]->AsNumber());
        };
        Data->Coast = (At(0)+At(1))*.5;
        Data->Along = (At(1)-At(0)).GetSafeNormal2D();
    }
    Data->LastScan = FVector(0.,0.,-1.e6);
    Data->Seeded = true;
}

void UAirLife::SetFeeders(const TArray<FVector>& Spots)
{
    if (!Data) Data = MakeShared<FDniproAirData>();
    TArray<DniproAir::FFlock> Next;
    for (const FVector& Spot : Spots)
    {
        const auto* Known = Data->Flocks.FindByPredicate([&](const DniproAir::FFlock& F)
        {
            return FVector::DistSquared2D(F.Spot, Spot) < 100. * 100.;
        });
        auto& Flock = Next.Add_GetRef(Known ? *Known : DniproAir::FFlock());
        Flock.Spot = Spot;
    }
    Data->Flocks = MoveTemp(Next);
}

void UAirLife::BeginPlay()
{
    Super::BeginPlay();
    if (!Data) Data = MakeShared<FDniproAirData>();
    UMaterialInterface* Base = LoadObject<UMaterialInterface>(nullptr,TEXT("/Game/Dnipro/M_Base.M_Base"));
    if (!Base || !GetOwner()) { SetComponentTickEnabled(false); return; }
    for (int32 I = 0; I < 4; ++I)
    {
        auto* Mesh = NewObject<UProceduralMeshComponent>(GetOwner(), NAME_None, RF_Transient);
        Mesh->SetupAttachment(GetOwner()->GetRootComponent());
        Mesh->SetAbsolute(true,true,true);
        Mesh->SetMobility(EComponentMobility::Movable);
        Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
        Mesh->SetGenerateOverlapEvents(false);
        Mesh->SetCanEverAffectNavigation(false);
        Mesh->SetCastShadow(false);
        Mesh->SetMaterial(0,Base);
        Mesh->RegisterComponent();
        Layers.Add(Mesh);
    }
}

void UAirLife::TickComponent(float DeltaTime, ELevelTick TickType,
                             FActorComponentTickFunction* ThisTickFunction)
{
    Super::TickComponent(DeltaTime,TickType,ThisTickFunction);
    if (!Data || Layers.Num() != 4 || !GetOwner()) return;
    using namespace DniproAir;
    if (!Data->Seeded)
    {
        Data->Seeded = true;
        if (const auto Source = DniproSpace::Read(TEXT("world.json"))) SeedVerges(*Source);
    }
    const FVector Here = GetOwner()->GetActorLocation();
    Data->Time += DeltaTime;
    if (Data->Time >= Data->NextBirdTick)
    {
        Data->NextBirdTick = FMath::Max(Data->NextBirdTick + 1./34.,Data->Time);
        Data->Batch[Roofs].Reset();
        RoofBirds(Data->Batch[Roofs], Here, Data->Time);
        Data->Batch[Roofs].Submit(Layers[Roofs]);
        Data->Batch[Shore].Reset();
        if (Data->HasShore && FVector::DistSquared2D(Here,Data->Coast) < 25600.*25600.)
            ShoreBirds(Data->Batch[Shore], Data->Time, Data->Coast, Data->Along);
        Data->Batch[Shore].Submit(Layers[Shore]);
        Data->Batch[Feeders].Reset();
        Data->Feeding(Here);
        Data->Batch[Feeders].Submit(Layers[Feeders]);
    }
    Data->Batch[Verge].Reset();
    Data->Insects(Here);
    Data->Batch[Verge].Submit(Layers[Verge]);
}

void UAirLife::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
    for (auto& Mesh : Layers)
        if (IsValid(Mesh.Get())) Mesh->DestroyComponent();
    Layers.Reset();
    Data.Reset();
    Super::EndPlay(EndPlayReason);
}
