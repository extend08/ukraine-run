#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "DniproBake.generated.h"

// Editor-only preparation called from Tools/lumen_proxies.py.
UCLASS()
class UKRAINERUN_API UDniproBake : public UBlueprintFunctionLibrary
{
    GENERATED_BODY()
public:
    // Cuts every road tile into 35 m cells and saves each as a static mesh in
    // /Game/Dnipro/Lumen. The game places them hidden next to the procedural
    // city, so Lumen gets distance fields and surface cards for the blocks.
    // Writes DniproData/lumen.json. Returns the number of cells, or -1.
    UFUNCTION(BlueprintCallable,Category="Dnipro")
    static int32 BakeLumenProxies(bool bOnlyMissing);
};
