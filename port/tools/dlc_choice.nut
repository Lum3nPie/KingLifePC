// Add-on content (DLC) on or off per kingdom (Liara): at New Game the player picks which DLC groups
// the new kingdom uses (Outfits, Quests and places, Tribes), each save keeps its own choice, and the
// save slots show it ("DLC: All", "DLC: Off", or the groups). Added before class ArchPackageManager
// in the DLC copies of ProgramArchlordComp (packs 8-10) by make_fps60_scripts.py; without DLC the
// game runs content 2's scripts, which have no packs and need none of this.
//
// The game already notes in each save the names of the packs it was played with
// (::arch.game[slot].packages, from ArchPackageManager.getPackageList) and refuses a save whose packs
// are missing. Here, the packs a kingdom does not use are left out of ::lkPackOff's complement: the
// manager's loops (flags, data, load-time updates, the list written in the save) and the world's
// createPackData go through ::lkActivePacks(), so a pack that is off sets no flag, opens no dungeon,
// adds no costume, and is not written in the save. Loading a save takes its list again.
// Pack 1000 (the game's own free pack, ::arch.pack1000) is not DLC and stays on.
::lkPackOff		<- {};		// pack index -> true: installed but off for this kingdom
::lkDlcOn		<- [ true, true, true ];	// New Game choice, per group (kept for the session)
::lkDlcRows		<- [];		// values of the choice window's rows
::lkDlcLast		<- 100;		// value of the row chosen last
::lkDlcNames	<- [ "Outfits", "Quests and places", "Tribes" ];
function	lkDlcLog( text )
{
	// A line in the runtime's console.log (the "#lk:log:" command of hle/lifeking_options.cpp).
	try{
		::menuManager._platformMenuManager.setTextBoxText( -3, "#lk:log:dlc " + text );
	}
	catch( e ){
	}
}
function	lkGroupOf( index )
{
	// 0 Outfits: king and minister costumes (packs 11, 12, 14, 15).
	// 2 Tribes: Lilty, Selkie and Yuke homes (packs 3, 4, 5).
	// 1 Quests and places: the rest (2 shrines, 6, 7 third shops, 8 Infinite Tower, 9 castle, 10 library).
	if( index == 11 || index == 12 || index == 14 || index == 15 ){
		return 0;
	}
	if( index >= 3 && index <= 5 ){
		return 2;
	}
	return 1;
}
function	lkGroupInstalled( group )
{
	foreach( index, package in ::pack ){
		if( index != 1000 && ::lkGroupOf( index ) == group ){
			return true;
		}
	}
	return false;
}
function	lkHasDlc()
{
	foreach( index, package in ::pack ){
		if( index != 1000 ){
			return true;
		}
	}
	return false;
}
function	lkActivePacks( why )
{
	local active = {};
	local names = "";
	foreach( index, package in ::pack ){
		if( !( index in ::lkPackOff ) ){
			active[ index ] <- package;
			names += " " + package[ 0 ];
		}
	}
	if( why != null ){
		::lkDlcLog( why + ":" + names );
	}
	return active;
}
function	lkCostumes()
{
	// [ pack, character, model label ] as the packs' addModels register them.
	return [
		[ 11, ::CHAR_KING, "MODEL_A_KING2" ],
		[ 12, ::CHAR_MINISTER, "MODEL_C_MINISTER2" ],
		[ 14, ::CHAR_KING, "MODEL_A_KING3" ],
		[ 15, ::CHAR_MINISTER, "MODEL_C_MINISTER3" ],
	];
}
function	lkSetPackOff( off )
{
	::lkPackOff = off;
	// Costumes stay registered for the session once a pack has added them (addCharacterModel refuses
	// a second time), so take them out of, or put them back in, the characters' lists here.
	foreach( c in ::lkCostumes() ){
		if( !( c[ 0 ] in ::pack ) || !( c[ 2 ] in ::getroottable() ) ){
			continue;
		}
		try{
			local ch = ::rom.characters.char[ c[ 1 ] ];
			if( c[ 0 ] in off ){
				if( "array" == typeof ch.model ){
					for( local k = ch.model.len() - 1; k >= 0; --k ){
						if( ch.model[ k ] == c[ 2 ] ){
							ch.model.remove( k );
						}
					}
				}
			}
			else{
				::addModelToCharacter( ch, c[ 2 ] );
			}
		}
		catch( e ){
			::lkDlcLog( "costume " + c[ 2 ] + " failed" );
		}
	}
	local list = "";
	foreach( index, v in off ){
		list += " " + index;
	}
	::lkDlcLog( "off:" + list );
}
function	lkPackIndexOfName( name )
{
	// "p11" -> 11; -1 for any other name ("pack1000").
	if( name.len() < 2 || name[ 0 ] != 'p' || name[ 1 ] < '0' || name[ 1 ] > '9' ){
		return -1;
	}
	return name.slice( 1 ).tointeger();
}
function	lkSavePackages( slot )
{
	if( slot < 0 || !( "arch" in ::getroottable() ) || slot >= ::arch.game.len() ){
		return null;
	}
	local game = ::arch.game[ slot ];
	if( game == false || game == null || !( "packages" in game ) ){
		return null;
	}
	return game.packages;
}
function	lkPacksFromSave( slot )
{
	// Loading a save (or a New Game+ from it): the packs it was played with.
	local names = ::lkSavePackages( slot );
	if( names == null ){
		names = [];
	}
	local off = {};
	foreach( index, package in ::pack ){
		if( index == 1000 ){
			continue;
		}
		local found = false;
		foreach( name in names ){
			if( name == package[ 0 ] ){
				found = true;
				break;
			}
		}
		if( !found ){
			off[ index ] <- true;
		}
	}
	::lkSetPackOff( off );
}
function	lkApplyDlcChoice()
{
	local off = {};
	foreach( index, package in ::pack ){
		if( index != 1000 && !::lkDlcOn[ ::lkGroupOf( index ) ] ){
			off[ index ] <- true;
		}
	}
	::lkSetPackOff( off );
}
function	lkDlcFill( w, sel )
{
	// The New Game window: Start, one row per installed group (a choice turns it on / off), Back.
	w.clear();
	w.addText( "DLC for this new kingdom:\n" );
	::lkDlcRows = [];
	w.addTextSelect( "Start", 100 );
	::lkDlcRows.append( 100 );
	for( local g = 0; g < 3; ++g ){
		if( ::lkGroupInstalled( g ) ){
			w.addTextSelect( ::lkDlcNames[ g ] + ": " + ( ::lkDlcOn[ g ] ? "On" : "Off" ), g );
			::lkDlcRows.append( g );
		}
	}
	w.addTextSelect( "Back", 200 );
	::lkDlcRows.append( 200 );
	local row = 0;
	foreach( i, v in ::lkDlcRows ){
		if( v == sel ){
			row = i;
		}
	}
	w.setSelectIndex( row );
	w.setCancelSelectIndex( ::lkDlcRows.len() - 1 );
}
function	lkDlcPick( w )
{
	// The player's choice in the New Game window (MenuTitle steps 700-701, make_fps60_scripts.py):
	// 0 a group turned on / off (the window is filled again, cursor kept), 1 start, 2 back.
	local value = w.getSelectValue();
	::lkDlcLast = value;
	if( value == 100 ){
		::lkApplyDlcChoice();
		return 1;
	}
	if( value == 200 || value == null ){
		return 2;
	}
	::lkDlcOn[ value ] = !::lkDlcOn[ value ];
	::lkDlcFill( w, value );
	return 0;
}
function	lkDlcStamp( slot )
{
	// "DLC: All", "DLC: Off" or the groups on, for a save slot; "" when nothing to say.
	local names = ::lkSavePackages( slot );
	if( names == null ){
		return "";
	}
	local on = [ false, false, false ];
	foreach( name in names ){
		local index = ::lkPackIndexOfName( name );
		if( index > 0 && index != 1000 ){
			on[ ::lkGroupOf( index ) ] = true;
		}
	}
	local all = true;
	local none = true;
	local list = "";
	for( local g = 0; g < 3; ++g ){
		if( on[ g ] ){
			none = false;
			list += ( list == "" ? "" : ", " ) + ::lkDlcNames[ g ];
		}
		else
		if( ::lkGroupInstalled( g ) ){
			all = false;
		}
	}
	if( none ){
		return "DLC: Off";
	}
	if( all ){
		return "DLC: All";
	}
	return "DLC: " + list;
}
function	lkDlcStampTo( box, slot )
{
	try{
		if( !::lkHasDlc() || !::saveData.hasGame( slot ) ){
			return;
		}
		local stamp = ::lkDlcStamp( slot );
		if( stamp != "" ){
			box.addText( "   " + stamp );
		}
	}
	catch( e ){
		::lkDlcLog( "stamp failed" );
	}
}
