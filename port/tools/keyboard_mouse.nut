	// The mouse on the name keyboard (Liara; menu_mouse.nut calls it once a frame, inserted at the top of
	// class MenuKeyboard by make_fps60_scripts.py): the key or button under the mouse is selected, a
	// click presses it (the click is the A button). True when the mouse is on the selected one, false
	// when it is elsewhere (a click there does nothing), null outside the typing step.
	function	lkMouse( pm, hover, click )
	{
		if( _step != STEP_INPUT ){
			return null;	// its messages and Yes / No: the lists of options
		}
		// The buttons under the keys (modes, arrows, Delete, OK); the hidden ones are not on screen.
		local funcs = [
			[ FUNC_HIRA, _textModeHira ], [ FUNC_KATA, _textModeKata ], [ FUNC_ALPHA, _textModeAlpha ],
			[ FUNC_LEFT, _paneModeLeft ], [ FUNC_RIGHT, _paneModeRight ],
			[ FUNC_DEL, _textModeDel ], [ FUNC_OK, _textModeOK ],
		];
		foreach( f in funcs ){
			if( ::lkMouseOver( pm, f[1], 0.15 ) ){
				if( hover && ( _select != SELECT_FUNC || _func != f[0] ) ){
					local prevSelect = _select;
					local prevFunc = _func;
					_select = SELECT_FUNC;
					setFunc( f[0] );
					if( prevSelect != _select || prevFunc != _func ){
						playCursorSE();
					}
				}
				return ( _select == SELECT_FUNC && _func == f[0] );
			}
		}
		// The keys: the cursor's centre is on the key (its pane is centred), in the keyboard's space.
		local p = ::lkMouseAt( pm, _paneKeyCursor, true );
		if( p == null || !p[2] ){
			return false;
		}
		local left = MenuKeyboard.KEY_CURSOR_LEFT;
		if( ::CGAME_REGIONCODE_JP != ::CGetRegionCode() ){
			left = left - 4;
		}
		local fx = ( p[0] - left ) / MenuKeyboard.KEY_STEP_X;
		local fy = ( MenuKeyboard.KEY_CURSOR_TOP - p[1] ) / MenuKeyboard.KEY_STEP_Y;
		if( fx < -0.5 || fy < -0.5 ){
			return false;
		}
		local x = ( fx + 0.5 ).tointeger();
		local y = ( fy + 0.5 ).tointeger();
		if( x >= _keyNumX || y >= _keyNumY || ( x % 6 ) == 5 ){
			return false;
		}
		if( hover && ( _select != SELECT_WORD || _keyCursorX != x || _keyCursorY != y ) ){
			_keyCursorX = x;
			_keyCursorY = y;
			setSelect( SELECT_WORD );
			playCursorSE();
		}
		return ( _select == SELECT_WORD && _keyCursorX == x && _keyCursorY == y );
	}
