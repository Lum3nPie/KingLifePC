// The mouse in the game's menus (Liara): hover an option to select it, click to confirm it, the
// wheel goes up and down. Added before class MenuManager (ProgramSystemComp.nut) by
// make_fps60_scripts.py; MenuManager.updateAction calls lkMenuMouse once a frame and every MenuCursor
// (the lists of options) is noted in ::lkCursors. The runtime answers through two natives called with
// ids that no object has (runtime/src/hle/lifeking_menu_mouse.cpp).
::lkCursors		<- [];
::lkMouseErrors	<- 0;
::lkMouseResp	<- null;	// weakrefs (a slot gives the object, or null once it is gone): the last list
							// that the mouse moved through a menu's Up / Down,
::lkMouseRespMenu	<- null;	// and that menu
::lkMouseStage	<- "";
::lkOptionsRequest	<- 0;	// frames left to take the player's ask for the Options (Esc, View / Create)
::lkWalkingFrames	<- 0;	// frames left of "the king walks under the player's control"
function	lkOptionsWanted()
{
	// ModeGameWalking (make_fps60_scripts.py): the player asked for the Options menu.
	if( ::lkOptionsRequest > 0 ){
		::lkOptionsRequest = 0;
		return true;
	}
	return false;
}
::lkSelfHidden	<- false;	// lkSelfBody hid the king's model
function	lkSelfBody( hide )
{
	// First person with "Show own body" off (runtime hle/lifeking_camera.cpp): the king's model is
	// hidden while the eyes hold the view, and shown again after, unless the game itself hid him
	// meanwhile (ArchActor._bHide, a scene).
	if( hide == ::lkSelfHidden ){
		return;
	}
	try{
		local king = ::world.getSelf();
		if( king == null || king._actorResourceID < 0 ){
			return;
		}
		if( hide ){
			::worldEngine.setVisibility( king._actorResourceID, false );
		}
		else
		if( !king._bHide ){
			::worldEngine.setVisibility( king._actorResourceID, true );
		}
		::lkSelfHidden = hide;
	}
	catch( e ){
		::lkSelfHidden = hide;
	}
}
function	lkMouseDelta( pm )
{
	// The top view's cursor (ModeGameViewCity, make_fps60_scripts.py): the mouse's move since the
	// last frame as a push of the stick, [ right, up ]; null when it did not move.
	local dx = pm.getObjectTransX( -3 );
	local dy = pm.getObjectTransY( -3 );
	if( dx == 0.0 && dy == 0.0 ){
		return null;
	}
	local k = 40.0;
	return [ dx * k, -dy * k ];
}
function	lkDeref( w )
{
	// What a weak reference holds. Squirrel hands the object itself out of a table slot or an array
	// that keeps a weak reference, so this takes either.
	if( typeof( w ) == "weakref" ){
		return w.ref();
	}
	return w;
}
function	lkMax( a, b )
{
	return ( a > b ) ? a : b;
}
function	lkMin( a, b )
{
	return ( a < b ) ? a : b;
}
function	lkMouseLog( pm, text, err )
{
	// A line in the runtime's console.log (the "#lk:log:" command of hle/lifeking_options.cpp).
	try{
		local what = ( typeof( err ) == "string" ) ? err : typeof( err );
		pm.setTextBoxText( -3, "#lk:log:" + text + what );
	}
	catch( e ){
	}
}
function	lkMouseBox( pm, obj )
{
	// The mouse in the box of a menu object's pane, [ 0..1 left to right, 0..1 top to bottom ]; null
	// when the object is not on screen or the mouse is not over the picture.
	if( obj == null || !( "_objectID" in obj ) ){
		return null;
	}
	local id = obj._objectID;
	if( id < 0 ){
		return null;
	}
	local code = -500000000 - id;
	local u = pm.getObjectTransX( code );
	if( u > 80000.0 ){
		return null;
	}
	return [ u, pm.getObjectTransY( code ) ];
}
function	lkMouseOver( pm, obj, margin )
{
	// The mouse is on a menu object's pane (margin: a part of its size added on each side).
	local b = ::lkMouseBox( pm, obj );
	return b != null && b[0] >= -margin && b[0] <= 1.0 + margin && b[1] >= -margin && b[1] <= 1.0 + margin;
}
function	lkMouseAt( pm, obj, parentSpace )
{
	// The mouse in the space of a menu object's pane (or of its parent): [ x, y, over the picture ],
	// null when the object is not on screen.
	if( obj == null ){
		return null;
	}
	local id = obj._objectID;
	if( id < 0 ){
		return null;
	}
	local code = -4 - id * 2;
	if( parentSpace ){
		code = code - 1;
	}
	local x = pm.getObjectTransX( code );
	if( x > 90000.0 ){
		return null;
	}
	if( x > 80000.0 ){
		return [ 0.0, 0.0, false ];
	}
	return [ x, pm.getObjectTransY( code ), true ];
}
function	lkMouseInRect( p, rc )
{
	if( p == null || !p[2] || typeof( rc ) != "instance" ){
		return false;
	}
	local l = rc.left;
	local r = rc.right;
	local t = rc.top;
	local b = rc.bottom;
	if( l > r ){
		local s = l;
		l = r;
		r = s;
	}
	if( b > t ){
		local s = b;
		b = t;
		t = s;
	}
	return ( l <= p[0] && p[0] <= r && b <= p[1] && p[1] <= t );
}
function	lkMouseCursor( pm, menu, resp, c )
{
	// One list of options: [ it is on screen and belongs to the current menu, index of the option
	// under the mouse or null ], null when it is not on screen.
	local items = c._arraySelectItem;
	if( items == null || items.len() == 0 ){
		return null;
	}
	local first = items[0];
	if( first instanceof ::MenuSelectItemMessageBox ){
		local box = first._messageBox;
		if( box == null || box._objectID < 0 || !box._cursorActive ){
			return null;
		}
		local p = ::lkMouseAt( pm, box, false );
		if( p == null ){
			return null;
		}
		local owned = ( box._menu == menu || c == resp );
		if( !p[2] ){
			return [ owned, null ];
		}
		// Lines scrolled out of the box are not options to click; a line is the box's whole width.
		local vrc = box.getRect();
		local vt = null;
		local vb = null;
		local vl = null;
		local vr = null;
		if( typeof( vrc ) == "instance" && vrc.top != vrc.bottom && vrc.left != vrc.right ){
			vt = ::lkMax( vrc.top, vrc.bottom ) + 2;
			vb = ::lkMin( vrc.top, vrc.bottom ) - 2;
			vl = ::lkMin( vrc.left, vrc.right );
			vr = ::lkMax( vrc.left, vrc.right );
		}
		foreach( idx, item in items ){
			local rc = item.getRect();
			if( typeof( rc ) != "instance" ){
				continue;
			}
			if( vt != null ){
				if( ::lkMax( rc.top, rc.bottom ) > vt || ::lkMin( rc.top, rc.bottom ) < vb ){
					continue;
				}
				local wide = ::CRect();
				wide.left = ::lkMin( ::lkMin( rc.left, rc.right ), vl );
				wide.right = ::lkMax( ::lkMax( rc.left, rc.right ), vr );
				wide.top = rc.top;
				wide.bottom = rc.bottom;
				rc = wide;
			}
			if( ::lkMouseInRect( p, rc ) ){
				return [ owned, idx ];
			}
		}
		return [ owned, null ];
	}
	if( first instanceof ::MenuSelectItemPane ){
		local shown = false;
		local owned = false;
		foreach( idx, item in items ){
			local pane = item._pane;
			if( pane == null ){
				continue;
			}
			local p = ::lkMouseAt( pm, pane, true );
			if( p == null ){
				continue;
			}
			shown = true;
			owned = ( pane._menu == menu || c == resp );
			if( ::lkMouseInRect( p, item.getRect() ) ){
				return [ owned, idx ];
			}
		}
		return shown ? [ owned, null ] : null;
	}
	return null;
}
function	lkMouseFind( pm, menu )
{
	// [ a list of the current menu is on screen, [ cursor, index ] of the option under the mouse or
	// null ]. A list of the current menu wins over one of another menu still on screen behind it. A
	// list belongs to the current menu when its objects were made by it, or when the current menu's
	// Up / Down moved it (the title menu's list belongs to a window of its own, for one). A list that
	// fails is left out (and logged), the others still work.
	local resp = null;
	local respMenu = ::lkDeref( ::lkMouseRespMenu );
	if( respMenu != null && respMenu == menu ){
		resp = ::lkDeref( ::lkMouseResp );
	}
	local list = false;
	local found = null;
	local foundOwned = false;
	foreach( w in ::lkCursors ){
		local c = ::lkDeref( w );
		if( c == null ){
			continue;
		}
		if( foundOwned ){
			continue;
		}
		local r = null;
		try{
			r = ::lkMouseCursor( pm, menu, resp, c );
		}
		catch( e ){
			::lkMouseErrors++;
			if( ::lkMouseErrors <= 10 ){
				::lkMouseLog( pm, "menu mouse: a list of options failed: ", e );
			}
		}
		if( r == null ){
			continue;
		}
		if( r[0] ){
			list = true;
		}
		if( r[1] != null && ( found == null || r[0] ) ){
			found = [ c, r[1] ];
			foundOwned = r[0];
		}
	}
	// Lists gone (their weak references now give null) leave the array.
	for( local i = ::lkCursors.len() - 1; i >= 0; i-- ){
		if( ::lkCursors[i] == null ){
			::lkCursors.remove( i );
		}
	}
	return [ list, found ];
}
function	lkMouseDrive( mm, c, target )
{
	// The menu's own Up / Down until its selection is the option under the mouse; stops as soon as a
	// step does not bring it closer (a list this menu does not move, a grid...).
	local now = c.getCurrentItemIndex();
	local guard = 0;
	while( now != target && guard < 48 ){
		guard++;
		mm.handleAction( ( target < now ) ? ::MENU_ACTION_UP : ::MENU_ACTION_DOWN );
		local next = c.getCurrentItemIndex();
		if( ::lkMax( next - target, target - next ) >= ::lkMax( now - target, target - now ) ){
			break;
		}
		now = next;
		if( mm._currentMenu != null ){
			::lkMouseResp = c.weakref();
			::lkMouseRespMenu = mm._currentMenu.weakref();
		}
	}
	return now == target;
}
function	lkMenuMouse( mm )
{
	// Once a frame, before the menu reads the buttons. The answer to the runtime: bit 0 a menu is
	// open, 1 a list of options is on screen, 2 the mouse is on the selected option, 3 a scene that
	// can be skipped is playing, 4 this went wrong (the runtime logs it).
	local pm = mm._platformMenuManager;
	local flags = 0;
	try{
		::lkMouseStage = "state";
		local st = pm.getObjectTransX( -2 ).tointeger();
		local moved = ( st & 1 ) != 0;
		local click = ( st & 2 ) != 0;
		local up = ( st >> 3 ) & 63;
		local down = ( st >> 9 ) & 63;
		if( ( st & 32768 ) != 0 ){
			::lkOptionsRequest = 10;
		}
		else
		if( ::lkOptionsRequest > 0 ){
			::lkOptionsRequest--;
		}
		if( ::lkWalkingFrames > 0 ){
			::lkWalkingFrames--;
			flags = flags | 32;
		}
		lkSelfBody( ( st & 65536 ) != 0 );
		local menu = mm._currentMenu;
		local open = ( menu != null && menu != mm._rootMenu );
		if( open ){
			flags = flags | 1;
		}
		try{
			if( ::getroottable().rawin( "eventManager" ) && ::eventManager != null ){
				if( ::eventManager.isOnSkipEvent() && ( ::eventManager._menuSkip == null ) ){
					flags = flags | 8;
				}
			}
		}
		catch( e ){
		}
		local active = open && menu.isActive();
		if( active ){
			for( local i = 0; i < up; i++ ){
				mm.handleAction( ::MENU_ACTION_UP );
			}
			for( local i = 0; i < down; i++ ){
				mm.handleAction( ::MENU_ACTION_DOWN );
			}
		}
		if( open ){
			local own = null;
			if( "lkMouse" in menu ){
				// A menu of its own: true, the mouse is on what A would confirm; false, the menu took the
				// mouse (a click there is not A); null, the lists of options below.
				::lkMouseStage = "lkMouse";
				own = menu.lkMouse( pm, active && ( moved || click ), active && click );
			}
			if( own != null ){
				flags = flags | 2;
				if( own ){
					flags = flags | 4;
				}
			}
			else{
				::lkMouseStage = "find";
				local hit = ::lkMouseFind( pm, menu );
				if( hit[0] ){
					flags = flags | 2;
				}
				local f = hit[1];
				if( f != null ){
					if( active && ( moved || click ) ){
						::lkMouseStage = "drive";
						::lkMouseDrive( mm, f[0], f[1] );
					}
					if( f[0].getCurrentItemIndex() == f[1] ){
						flags = flags | 4;
					}
				}
			}
		}
		else
		if( ::lkCursors.len() > 256 ){
			::lkMouseFind( pm, null );
		}
	}
	catch( e ){
		::lkMouseErrors++;
		flags = flags | 16;
		if( ::lkMouseErrors <= 10 ){
			::lkMouseLog( pm, "menu mouse script error (" + ::lkMouseStage + "): ", e );
		}
	}
	try{
		pm.getObjectTransY( -1000000000 - flags );
	}
	catch( e ){
	}
}
