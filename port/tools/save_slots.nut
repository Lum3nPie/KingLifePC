// Up to 100 save slots (Liara). Added before class ArchSaveData (ProgramSystemComp.nut, content 2
// and the DLC copies) by make_fps60_scripts.py.
//
// The game keeps one header per slot in ::arch.game (time, days, kingdom name, packs...) and the
// kingdom itself in DAT<slot>.SAV, so any slot number works once ::arch.game is long enough.
// ARCH.SAV keeps its own shape: the game's 3 slots, 1 block (the boot check refuses a smaller
// file, and older builds read it as before). The headers of slots 3-99 go in LKSLOTS.SAV, next to
// it: written with ARCH.SAV when one of them is used, read back after ARCH.SAV.
// The slot window (MenuWindowSaveData) keeps its 3 rows and scrolls: its list holds slot numbers,
// newest save first; New Game and the end-of-game save put a free slot at the top.
::LK_SLOT_MAX		<- 100;
::LK_SLOT_FILE		<- "LKSLOTS.SAV";
::LK_SLOT_BLOCKS	<- 5;		// 80 KB: 97 headers with every pack listed need about 50 KB
::lkSlotsOnDisk		<- false;	// LKSLOTS.SAV exists (so it is written again, also to clear a slot)
function	lkSlotsLog( text )
{
	try{
		::menuManager._platformMenuManager.setTextBoxText( -3, "#lk:log:slots " + text );
	}
	catch( e ){
	}
}
function	lkSlotsLoad()
{
	// End of ArchSaveData.initSaveData: ::arch.game to 100 slots, the extra headers from LKSLOTS.SAV.
	local game = ::arch.game;
	if( game.len() < ::LK_SLOT_MAX ){
		local n = game.len();
		game.resize( ::LK_SLOT_MAX );
		for( local i = n; i < ::LK_SLOT_MAX; i++ ){
			game[i] = false;
		}
	}
	local size = -1;
	try{
		size = ::CCheckSquirrel( ::LK_SLOT_FILE );
	}
	catch( e ){
		size = -1;
	}
	if( size == null || size < 0 ){
		return;
	}
	::lkSlotsOnDisk = true;
	local data = null;
	try{
		data = ::CLoadSquirrel( ::LK_SLOT_FILE );
	}
	catch( e ){
		data = null;
	}
	if( typeof data != "table" || !( "game" in data ) || typeof data.game != "array" ){
		lkSlotsLog( "LKSLOTS.SAV unreadable" );
		return;
	}
	local used = 0;
	foreach( i, entry in data.game ){
		local slot = 3 + i;
		if( slot < ::LK_SLOT_MAX && entry != false && entry != null ){
			game[slot] = entry;
			used++;
		}
	}
	lkSlotsLog( "loaded " + used + " extra slots" );
}
function	lkSaveArch( name, blocks, arch )
{
	// The game's CSaveSquirrel( SYS_FILE_NAME, SAVE_SYS_BLOCK, ::arch ): ARCH.SAV with slots 0-2,
	// then LKSLOTS.SAV with 3-99 when one of them is used (or the file is already there).
	local game = arch.game;
	local extra = false;
	if( game.len() > 3 ){
		for( local i = 3; i < game.len(); i++ ){
			if( game[i] != false ){
				extra = true;
				break;
			}
		}
	}
	local small = clone arch;
	small.game = game.slice( 0, sqMin( 3, game.len() ) );
	local result = ::CSaveSquirrel( name, blocks, small );
	if( result == null || result < 0 ){
		return result;
	}
	if( extra || ::lkSlotsOnDisk ){
		local more = { ver = 1, game = ( game.len() > 3 ) ? game.slice( 3 ) : [] };
		local r = ::CSaveSquirrel( ::LK_SLOT_FILE, ::LK_SLOT_BLOCKS, more );
		if( r == null || r < 0 ){
			lkSlotsLog( "LKSLOTS.SAV write failed: " + r );
			return r;
		}
		::lkSlotsOnDisk = true;
	}
	return result;
}
function	lkSlotNewer( a, b )
{
	// Slot a was saved after slot b (year, month, day, hour, minute; the last slot saved wins a tie,
	// then the lower slot). Compared field by field: the whole date does not fit a 32-bit integer.
	local ta = null;
	local tb = null;
	try{
		ta = ::arch.game[a].timeValue;
		tb = ::arch.game[b].timeValue;
	}
	catch( e ){
	}
	if( ta != null && tb != null ){
		for( local i = 0; i < 5; i++ ){
			if( ta[i] != tb[i] ){
				return ta[i] > tb[i];
			}
		}
	}
	if( a == ::arch.saveSlot ){
		return true;
	}
	if( b == ::arch.saveSlot ){
		return false;
	}
	return a < b;
}
function	lkSlotOrder( mode )
{
	// The slots the window lists: saves newest first (the last one saved first among equal times),
	// and for New Game (1) and the end-of-game save (2) the first free slot at the top.
	local used = [];
	local free = -1;
	foreach( i, entry in ::arch.game ){
		if( i >= ::LK_SLOT_MAX ){
			break;
		}
		if( entry != false ){
			used.append( i );
		}
		else
		if( free < 0 ){
			free = i;
		}
	}
	// Insertion sort (100 slots at most; the game's native sort refused this compare function).
	for( local i = 1; i < used.len(); i++ ){
		local s = used[i];
		local j = i - 1;
		while( j >= 0 && ::lkSlotNewer( s, used[j] ) ){
			used[j + 1] = used[j];
			j--;
		}
		used[j + 1] = s;
	}
	local list = [];
	if( mode != 0 && free >= 0 ){
		list.append( free );
	}
	foreach( s in used ){
		list.append( s );
	}
	if( list.len() == 0 ){
		list.append( 0 );
	}
	return list;
}
function	lkSlotFill( listControl, mode )
{
	// MenuWindowSaveData's constructor: the slot numbers in the list (one redraw, not one per slot).
	local order = [];
	try{
		order = ::lkSlotOrder( mode );
	}
	catch( e ){
		lkSlotsLog( "order failed: " + e );
		order = [ 0, 1, 2 ];
	}
	listControl._paramArray = order;
	listControl._index = 0;
	listControl._indexDisp = 0;
	listControl.updateDisp();
}
function	lkSlotOf( listControl )
{
	// MenuWindowSaveData.getCurrentIndex: the slot number of the chosen row (-1 after Back).
	if( listControl.getCurrentIndex() < 0 ){
		return -1;
	}
	local slot = listControl.getCurrentParam();
	return ( slot == null ) ? -1 : slot;
}
function	lkAnySave()
{
	foreach( entry in ::arch.game ){
		if( entry != false ){
			return true;
		}
	}
	return false;
}
