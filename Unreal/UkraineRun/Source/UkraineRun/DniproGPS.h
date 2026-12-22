#pragma once

#include "CoreMinimal.h"
#include "RoadRules.h"

#include <vector>

// A game-thread router. Inputs and outputs use the original map's east/north
// metres. Build once after loading the static obstacles and driveable roads.
class FDniproGPS
{
public:
    void Build(const TArray<TArray<FVector2D>>& Roads, const Dnipro::RoadRules& Rules);
    TArray<FVector2D> Route(const FVector2D& From, const FVector2D& To) const;

private:
    struct FLink
    {
        int32 Peer;
        double Length;
    };

    struct FNode
    {
        FVector2D Point;
        std::vector<FLink> Links;
        int32 Group = -1;
    };

    struct FEdge
    {
        int32 A;
        int32 B;
        FVector2D Delta;
        double Length;
    };

    struct FAttachment
    {
        int32 Edge = -1;
        double Fraction = 0.;
        FVector2D Point{0., 0.};
    };

    Dnipro::RoadRules Obstacles;
    std::vector<FNode> Nodes;
    std::vector<FEdge> Edges;
    bool Clear(const FVector2D& A, const FVector2D& B, double Radius) const;
    FAttachment Attach(const FVector2D& Position) const;

    // Dijkstra runs from the destination. The moving rider only needs a
    // projection onto a street and a walk along the cached next pointers.
    mutable FVector2D Destination{0., 0.};
    mutable FAttachment Goal;
    mutable std::vector<double> Costs;
    mutable std::vector<int32> Next;
    bool Prepare(const FVector2D& To) const;
};
