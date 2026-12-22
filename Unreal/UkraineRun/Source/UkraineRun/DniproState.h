#pragma once
#include "CoreMinimal.h"
#include "DriveSim.h"

struct FDniproPin
{
    FVector2D At;
    FString Name;
    double Radius=0;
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
    TArray<TArray<FVector2D>> Roads;
    TArray<FVector2D> Route;
    // On foot: 0 fists, 1 Makarov PM; rounds in the magazine, reloading,
    // aiming; the hero's health 0..100.
    int32 Weapon=0,Rounds=8,Kills=0;
    float Health=100.f,Reloading=0.f;
    bool Aiming=false;
};
