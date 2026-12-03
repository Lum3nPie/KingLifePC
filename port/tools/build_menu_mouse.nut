	// The mouse in the building menu (Liara; menu_mouse.nut calls it once a frame, inserted at the top
	// of class ArchConstructionTalkMenu by make_fps60_scripts.py): a click on an arrow of the building
	// choice is that direction (left / right: the category, up / down: the building). False on an
	// arrow (the click is not A there), null elsewhere (the menu's lists of options work as usual).
	function	lkMouse( pm, hover, click )
	{
		local arrows = [
			[ _paneArrowL, ::MENU_ACTION_LEFT ], [ _paneArrowR, ::MENU_ACTION_RIGHT ],
			[ _paneArrowUNull, ::MENU_ACTION_UP ], [ _paneArrowDNull, ::MENU_ACTION_DOWN ],
		];
		foreach( a in arrows ){
			if( a[0] != null && ::lkMouseOver( pm, a[0], 0.3 ) ){
				if( click ){
					getMenuManager().handleAction( a[1] );
				}
				return false;
			}
		}
		return null;
	}
