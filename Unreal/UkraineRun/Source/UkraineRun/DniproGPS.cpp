#include "DniproGPS.h"

#include <algorithm>
#include <cmath>
#include <functional>
#include <limits>
#include <map>
#include <queue>
#include <utility>

namespace
{
constexpr double RoadRadius = .64;
constexpr double SpurLimit = 160.;

double MapDistanceSquared(const FVector2D& A, const FVector2D& B)
{
    const double X = A.X - B.X, Y = A.Y - B.Y;
    return X*X + Y*Y;
}
}

bool FDniproGPS::Clear(const FVector2D& A, const FVector2D& B, double Radius) const
{
    if (Obstacles.blocked(A.X, A.Y, Radius) || Obstacles.blocked(B.X, B.Y, Radius))
        return false;

    // The overlapping discs cover the whole segment, even at thin fences.
    // A .64 m radius at .4 m spacing leaves >= .607 m for the .59 m scooter.
    const double Length = std::sqrt(MapDistanceSquared(A, B));
    const int32 Steps = static_cast<int32>(std::ceil(Length / (.625 * Radius)));
    for (int32 I = 1; I < Steps; ++I)
    {
        const FVector2D P = A + (B - A) * (static_cast<double>(I) / Steps);
        if (Obstacles.blocked(P.X, P.Y, Radius)) return false;
    }
    return true;
}

void FDniproGPS::Build(const TArray<TArray<FVector2D>>& Roads, const Dnipro::RoadRules& Rules)
{
    Obstacles = Rules;
    Nodes.clear();
    Edges.clear();
    Goal = {};
    Costs.clear();
    Next.clear();

    std::map<std::pair<double, double>, int32> ByPoint;
    auto Vertex = [&](const FVector2D& P) -> int32
    {
        const auto Item = ByPoint.emplace(std::make_pair(P.X, P.Y), static_cast<int32>(Nodes.size()));
        if (Item.second) Nodes.push_back({P, {}, -1});
        return Item.first->second;
    };

    for (const TArray<FVector2D>& Road : Roads)
    {
        for (int32 I = 1; I < Road.Num(); ++I)
        {
            const FVector2D& A = Road[I-1];
            const FVector2D& B = Road[I];
            const double Length = std::sqrt(MapDistanceSquared(A, B));
            if (!std::isfinite(Length) || Length < .01 || !Clear(A, B, RoadRadius)) continue;
            const int32 U = Vertex(A);
            const int32 V = Vertex(B);
            Nodes[U].Links.push_back({V, Length});
            Nodes[V].Links.push_back({U, Length});
            Edges.push_back({U, V, B-A, Length});
        }
    }

    // Isolated fragments at the clipped city boundary should not steal the
    // nearest projection from the main street network.
    int32 MainGroup = -1;
    std::size_t Largest = 0;
    std::vector<int32> Pending;
    for (int32 Start = 0; Start < static_cast<int32>(Nodes.size()); ++Start)
    {
        if (Nodes[Start].Group != -1) continue;
        Nodes[Start].Group = Start;
        Pending.clear();
        Pending.push_back(Start);
        for (std::size_t I = 0; I < Pending.size(); ++I)
        {
            for (const FLink& Link : Nodes[Pending[I]].Links)
            {
                FNode& Peer = Nodes[Link.Peer];
                if (Peer.Group != -1) continue;
                Peer.Group = Start;
                Pending.push_back(Link.Peer);
            }
        }
        if (Pending.size() > Largest)
        {
            Largest = Pending.size();
            MainGroup = Start;
        }
    }
    Edges.erase(std::remove_if(Edges.begin(), Edges.end(), [&](const FEdge& E)
    {
        return Nodes[E.A].Group != MainGroup;
    }), Edges.end());
}

FDniproGPS::FAttachment FDniproGPS::Attach(const FVector2D& Position) const
{
    // A pedestrian can stand closer to a wall than the scooter can.
    const double Radius = Obstacles.blocked(Position.X, Position.Y, RoadRadius) ? .275 : RoadRadius;
    if (Obstacles.blocked(Position.X, Position.Y, Radius)) return {};
    auto Project = [&](const FEdge& Edge)
    {
        const FVector2D Offset = Position - Nodes[Edge.A].Point;
        const double Dot = Offset.X*Edge.Delta.X + Offset.Y*Edge.Delta.Y;
        return std::clamp(Dot / (Edge.Length*Edge.Length), 0., 1.);
    };
    FAttachment Nearest;
    double Best = SpurLimit * SpurLimit;
    for (int32 I = 0; I < static_cast<int32>(Edges.size()); ++I)
    {
        const FEdge& Edge = Edges[I];
        const double T = Project(Edge);
        const FVector2D Q = Nodes[Edge.A].Point + Edge.Delta*T;
        const double Dist = MapDistanceSquared(Position, Q);
        if (Dist < Best)
        {
            Nearest = {I, T, Q};
            Best = Dist;
        }
    }
    if (Nearest.Edge < 0 || Clear(Position, Nearest.Point, Radius)) return Nearest;

    // The nearest road may be behind a building. Consider alternate streets
    // and their endpoints, without ever drawing an unchecked leg to a wall.
    FAttachment Visible;
    Best = SpurLimit * SpurLimit;
    for (int32 I = 0; I < static_cast<int32>(Edges.size()); ++I)
    {
        const FEdge& Edge = Edges[I];
        const FVector2D& A = Nodes[Edge.A].Point;
        const double T = Project(Edge);
        const FVector2D Q = A + Edge.Delta*T;
        if (MapDistanceSquared(Position,Q) >= Best) continue;
        for (const double F : {T, T < .5 ? 0. : 1., T < .5 ? 1. : 0.})
        {
            const FVector2D Candidate = A + Edge.Delta*F;
            const double Dist = MapDistanceSquared(Position, Candidate);
            if (Dist < Best && Clear(Position, Candidate, Radius))
            {
                Best = Dist;
                Visible = {I, F, Candidate};
                break;
            }
        }
    }
    return Visible;
}

bool FDniproGPS::Prepare(const FVector2D& To) const
{
    if (Goal.Edge >= 0 && Destination.X == To.X && Destination.Y == To.Y) return true;
    Goal = Attach(To);
    if (Goal.Edge < 0) return false;
    Destination = To;
    Costs.assign(Nodes.size(), std::numeric_limits<double>::infinity());
    Next.assign(Nodes.size(), -1);
    using FEntry = std::pair<double, int32>;
    std::priority_queue<FEntry, std::vector<FEntry>, std::greater<FEntry>> Queue;
    auto Relax = [&](int32 Id, double Cost, int32 Parent)
    {
        if (Cost >= Costs[Id]) return;
        Costs[Id] = Cost;
        Next[Id] = Parent;
        Queue.emplace(Cost, Id);
    };
    const FEdge& Edge = Edges[Goal.Edge];
    Relax(Edge.A, Edge.Length * Goal.Fraction, -1);
    Relax(Edge.B, Edge.Length * (1. - Goal.Fraction), -1);
    while (!Queue.empty())
    {
        const auto [Cost, Id] = Queue.top();
        Queue.pop();
        if (Cost > Costs[Id]) continue;
        for (const FLink& Link : Nodes[Id].Links)
            Relax(Link.Peer, Cost + Link.Length, Id);
    }
    return true;
}

TArray<FVector2D> FDniproGPS::Route(const FVector2D& From, const FVector2D& To) const
{
    TArray<FVector2D> Path;
    const double Dist = MapDistanceSquared(From, To);
    if (!std::isfinite(Dist)) return Path;
    if (Dist < 12.*12. && Clear(From, To, RoadRadius))
    {
        Path.Add(From);
        Path.Add(To);
        return Path;
    }
    if (!Prepare(To)) return Path;
    const FAttachment Start = Attach(From);
    if (Start.Edge < 0) return Path;
    auto Append = [&](const FVector2D& P)
    {
        if (Path.Num() == 0 || MapDistanceSquared(Path.Last(), P) > 1.e-12) Path.Add(P);
    };
    Append(From);
    Append(Start.Point);
    if (Start.Edge != Goal.Edge)
    {
        const FEdge& Edge = Edges[Start.Edge];
        int32 Id = Costs[Edge.A] + Start.Fraction*Edge.Length <=
                   Costs[Edge.B] + (1.-Start.Fraction)*Edge.Length ? Edge.A : Edge.B;
        while (Id >= 0)
        {
            Append(Nodes[Id].Point);
            Id = Next[Id];
        }
    }
    Append(Goal.Point);
    Append(To);
    return Path;
}
