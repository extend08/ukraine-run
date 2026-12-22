#pragma once
#include "CoreMinimal.h"
#include "DriveSim.h"

struct FDniproPin
{
    FVector2D At;
    FString Name;
    double Radius=0;
    // Heading on arrival; for a photo place also where to look, the tilt, the
    // lens and the turn of the view back (radians, field of view in degrees).
    double Ride=0;
    bool Scenic=false;
    double Look=0,Pitch=0,Fov=60,Back=0;
};

struct FDniproTurn
{
    FVector2D At;
    double Radius=0;
    FString Hint;
};

// Part of a map with its own name: inside Box, or everywhere when it has none.
struct FDniproArea
{
    FString Name;
    FVector2D Label=FVector2D::ZeroVector;
    FBox2D Box=FBox2D(FVector2D(-1.e9,-1.e9),FVector2D(1.e9,1.e9));
};

struct FDniproTownName
{
    FString Slug,Title;
};

// What the running city says about itself, world.json "city" (src/game.py).
struct FDniproTown
{
    FString Slug,Title,Name,Caption,Greeting,Radio;
    double MinX=0,MinY=0,MaxX=2240,MaxY=2240;
    int32 Start=0;
    TArray<int32> Shortcuts,Labels,Stops;
    TArray<double> StopSeconds;
    FString StopHint,TourName,TourDone;
    int32 TourPlace=INDEX_NONE;
    double TourRide=0;
    TArray<FDniproTurn> Tour;
    TArray<FDniproArea> Areas;
    // The two ends of the water's edge at a beach.
    TArray<FVector2D> Beach;
    bool FilmSet=false;
};

struct FDniproState
{
    Dnipro::DriveSim Sim;
    bool Studio=false;
    bool RadioInfo=false, RadioPlaying=false, AmbientOn=true;
    int32 RadioLevel=30;
    FString TrackName;
    int32 Collapsed=0;
    float Feedback=0.f;
    int32 BrokenProps=0,WallMarks=0;
    bool MapOpen=false, Hidden=false, Settings=false;
    int32 Selected=3, Preference=0, Cash=0, TourIndex=-1, JobIndex=-1;
    float Seconds=0;
    FVector2D Target=FVector2D::ZeroVector;
    bool HasTarget=false;
    FString TargetName, VehicleName, Notice;
    TArray<FDniproPin> Pins;
    FDniproTown Town;
    // Cities installed next to this one, for the list on the map screen.
    TArray<FDniproTownName> Towns;
    bool TownsOpen=false;
    int32 TownPick=0;
    TArray<TArray<FVector2D>> Roads;
    TArray<FVector2D> Route;
    // On foot: 0 fists, 1 Makarov PM; rounds in the magazine, reloading,
    // aiming; the hero's health 0..100.
    int32 Weapon=0,Rounds=8,Kills=0;
    float Health=100.f,Reloading=0.f;
    bool Aiming=false;
};
