#pragma once

#include "CoreMinimal.h"

struct FNeighbour;

// The walkers of StreetLife.cpp, shared with the fights (Combat.cpp).
namespace StreetLife
{
// Seconds a body takes to fall, lie and get up after a knock-down.
inline constexpr double FallTime=3.15;
void Show(FNeighbour& N,bool Visible);
void Advance(FNeighbour& N,double Travel,double TargetRun,double Dt);
void Pose(FNeighbour& N,double Time);
}
