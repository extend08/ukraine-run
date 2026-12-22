#include "DniproGameMode.h"
#include "DniproPawn.h"
#include "DniproHUD.h"

ADniproGameMode::ADniproGameMode()
{
    DefaultPawnClass=ADniproPawn::StaticClass();
    HUDClass=ADniproHUD::StaticClass();
}
