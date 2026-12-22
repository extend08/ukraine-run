#pragma once

#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "DniproHUD.generated.h"

UCLASS()
class UKRAINERUN_API ADniproHUD : public AHUD
{
    GENERATED_BODY()

public:
    virtual void DrawHUD() override;
};
