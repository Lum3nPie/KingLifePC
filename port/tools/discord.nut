// Discord status (Liara): the chapter and the day of the game, sent to the runtime when one changes
// (the "#lk:discord:<chapter>:<day>" command of hle/lifeking_options.cpp, hle/lifeking_discord.cpp).
// Called once a frame after lkMenuMouse. Day 0 or less: no game is loaded (title screen).
::lkDiscordChapter <- -100;
::lkDiscordDay <- -100;
function	lkDiscord( pm )
{
	try{
		if( !( "game" in ::getroottable() ) || ::game == null ){
			return;
		}
		local chapter = ::game.getChapter();
		local day = ::game.getDay();
		if( chapter == ::lkDiscordChapter && day == ::lkDiscordDay ){
			return;
		}
		::lkDiscordChapter = chapter;
		::lkDiscordDay = day;
		pm.setTextBoxText( -3, "#lk:discord:" + chapter + ":" + day );
	}
	catch( e ){
	}
}
