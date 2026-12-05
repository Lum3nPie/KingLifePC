class MenuOption extends Menu
{
	static _baseMenuOption = Menu;
	static VISIBLE_ROWS	= 5;
	static ROW_STEP		= 46.0;
	static WINDOW_W		= 560.0;
	static ARROW_SCALE	= 1.5;
	static VALUE_RAISE	= 5.0;	// the values' text sits lower in its box than the labels' (Liara's screenshot)
	_window 		= null;
	_paneCursorUD	= null;
	_paneCursorL	= null;
	_paneCursorM	= null;
	_paneCursorR	= null;
	_paneCursor1	= null;
	_paneCursor2	= null;
	_textTitle 		= null;
	_textMenu  		= null;
	_textValue		= null;
	_textSelect1R	= null;
	_textSelect2L	= null;
	_textSelect2R	= null;
	_textHelp		= null;
	_arrowL			= null;
	_arrowR			= null;
	_arrowT			= null;
	_arrowB			= null;
	_pages			= null;
	_titles			= null;
	_rows			= null;
	_page			= 0;
	_sel			= 0;
	_top			= 0;
	_mainSel		= 0;
	_visible		= 2;
	_firstY			= 20.0;
	_valueX			= 130.0;
	_bWait			= false;
	_bCameraUDReverse	= false;
	_bCameraLRReverse	= false;
	_bVibration			= false;
	_lkInPlay			= false;	// opened in play (Esc, View / Create): the world waits, the king stands
	constructor( menuManager, parentMenu )
	{
		_lkInPlay = ( "lkOptionsInPlay" in ::getroottable() ) && ::lkOptionsInPlay;
		::lkOptionsInPlay <- false;
		_baseMenuOption.constructor( menuManager, parentMenu );
		local paramTable =
		{
			rootPaneName	= "opn_win_nul"
			windowPaneName	= "opn_win_nul"
			layoutID		= MENU_LAYOUT_ID_COMMON,
			openAnimeName	= "common_win_opn_nam",
			closeAnimeName	= "common_win_cls_nam",
		};
		_window = MenuWindow( this, paramTable );
		_paneCursorUD	= MenuPane( this, "opn_cur_null" );
		_paneCursorL	= MenuPane( this, "opn_cur_img_L" );
		_paneCursorM	= MenuPane( this, "opn_cur_img_M" );
		_paneCursorR	= MenuPane( this, "opn_cur_img_R" );
		_paneCursor1	= MenuPane( this, "opn_cur_img_01" );
		_paneCursor2	= MenuPane( this, "opn_cur_img_02" );
		_textTitle = MenuTextBox( this, "opn_nam_tex" );
		_textMenu  = MenuTextBox( this, "opn_lst_tex" );
		_textValue = MenuTextBox( this, "opn_btn_tex_01" );
		_textSelect1R = MenuTextBox( this, "opn_btn_tex_04" );
		_textSelect2L = MenuTextBox( this, "opn_btn_tex_02" );
		_textSelect2R = MenuTextBox( this, "opn_btn_tex_05" );
		_textHelp		= MenuMessageBox( this, "opn_hip_tex" );
		_arrowL = MenuArrowIconTop( this );
		_arrowL.setParent( _window );
		_arrowL.setRotateZ( 90.0 );
		_arrowR = MenuArrowIconTop( this );
		_arrowR.setParent( _window );
		_arrowR.setRotateZ( -90.0 );
		_arrowT = MenuArrowIconTop( this );
		_arrowT.setParent( _window );
		_arrowB = MenuArrowIconBottom( this );
		_arrowB.setParent( _window );
		foreach( arrow in [ _arrowL, _arrowR, _arrowT, _arrowB ] ){
			arrow.setScaleX( ARROW_SCALE );
			arrow.setScaleY( ARROW_SCALE );
			arrow.setAlpha( 255 );
		}
		_bCameraUDReverse = ::Setting.isCameraUDReverse();
		_bCameraLRReverse = ::Setting.isCameraLRReverse();
		_bVibration = ::Setting.isVibration();
		_titles = [ "", "Controls", "Display", "Interface", "Sound" ];
		_pages = [
			[
				{ label = "", key = "=Controls", help = "Camera mode, direction and mouse speed, vibration, confirm button." },
				{ label = "", key = "=Display", help = "Resolution, screen, frame rate, field of view, detail and shadows." },
				{ label = "", key = "=Interface", help = "Language, the size of each part of the interface, and the text log." },
				{ label = "", key = "=Sound", help = "Volume of the game." },
			],
			[
				{ label = "Camera", key = "camera_mode", help = "Original is the game's own. Modern turns freely, wheel or L2/R2 zoom." },
				{ label = "Camera Up/Down", key = "camera_ud", help = "Direction of the camera when you tilt it up or down." },
				{ label = "Camera Left/Right", key = "camera_lr", help = "Direction of the camera when you turn it left or right." },
				{ label = "Vibration", key = "vibration", help = "Controller vibration." },
				{ label = "Confirm button", key = "confirm_button", help = "Nintendo: the right button confirms. Xbox / PlayStation: the bottom button confirms." },
				{ label = "Mouse camera speed", key = "mouse_sens", help = "How fast the mouse turns the camera (Modern, or the right-button drag)." },
			],
			[
				{ label = "Resolution", key = "resolution", help = "Size of the picture the game is drawn at. Auto follows the window." },
				{ label = "Screen", key = "display", help = "Play in a window or full screen." },
				{ label = "Frame rate", key = "game_fps", help = "Pictures per second; the game keeps its speed. Auto follows the screen. After a restart." },
				{ label = "VSync", key = "vsync", help = "Waits for the screen between pictures, without tearing." },
				{ label = "Show FPS", key = "fps", help = "Shows the number of pictures per second." },
				{ label = "Field of view", key = "fov", help = "100% is the game's own view. Above widens it, below narrows it." },
				{ label = "Max detail", key = "lod", help = "Characters and buildings always use their most detailed models." },
				{ label = "Shadow resolution", key = "shadow_res", help = "A higher resolution gives finer shadow edges." },
				{ label = "Shadow distance", key = "shadow_dist", help = "How far from the camera characters cast a shadow." },
				{ label = "Soft shadows", key = "soft", help = "Blurs the edges of the shadows." },
			],
			[
				{ label = "Language", key = "language", help = "Language of the text. It changes when you restart the game." },
				{ label = "Clock", key = "ui0", help = "The clock in the top-left corner, with crystals, gil and happiness." },
				{ label = "Notifications", key = "ui1", help = "The messages that slide in at the top right." },
				{ label = "Dialogue", key = "ui2", help = "Speech bubbles and event message windows." },
				{ label = "System messages", key = "ui3", help = "Save, load and confirmation windows." },
				{ label = "Keyboard", key = "ui4", help = "The name entry keyboard." },
				{ label = "Menus", key = "ui5", help = "Command menus, building menu, title menu and this window." },
				{ label = "Help bar", key = "ui6", help = "The help line at the bottom of the screen." },
				{ label = "Chapter titles", key = "ui7", help = "Chapter titles and the boss gauge." },
				{ label = "Over characters", key = "ui8", help = "Icons over characters and their HP and experience gauges." },
				{ label = "Room banner", key = "ui9", help = "The sign at the top of a room." },
				{ label = "Text log", key = "text_log", help = "Writes each text shown, with its table and ID, to lifeking_text_log.csv (translation review)." },
			],
			[
				{ label = "Volume", key = "volume", help = "Volume of the whole game." },
				{ label = "Mute", key = "mute", help = "Turns all the sound off." },
			],
		];
		_paneCursor1.setVisible( false );
		_paneCursor2.setVisible( false );
		_textSelect1R.setVisible( false );
		_textSelect2L.setVisible( false );
		_textSelect2R.setVisible( false );
		openPage( 0 );
		waitSelect();
		open();
	}
	function	onActive()
	{
		if( _lkInPlay ){
			::worldSimulator.pause( true );
			::world.getControlActor().disablePadControl();
		}
	}
	function	onInactive()
	{
		if( _lkInPlay ){
			::worldSimulator.pause( false );
			::world.getControlActor().enablePadControl();
		}
	}
	function	updateSetting()
	{
		::Setting.setCameraUDReverse( _bCameraUDReverse );
		::Setting.setCameraLRReverse( _bCameraLRReverse );
		::Setting.setVibration( _bVibration );
	}
	function	open()
	{
		_window.open();
		_baseMenuOption.open();
	}
	function	close()
	{
		_arrowL.setVisible( false );
		_arrowR.setVisible( false );
		_arrowT.setVisible( false );
		_arrowB.setVisible( false );
		_window.close();
		_baseMenuOption.close();
	}
	function	openPage( page )
	{
		_page = page;
		_rows = _pages[ page ];
		_sel = 0;
		if( page == 0 ){
			_sel = _mainSel;
		}
		_top = 0;
		_visible = _rows.len();
		if( _visible > VISIBLE_ROWS ){
			_visible = VISIBLE_ROWS;
		}
		if( _visible < 2 ){
			_visible = 2;
		}
		local titleSpace = ( page == 0 ) ? 0.0 : 40.0;
		local h = 180.0 + titleSpace + ( _visible - 2 ) * ROW_STEP;
		_firstY = h / 2.0 - 50.0 - titleSpace;
		_textTitle.setVisible( page != 0 );
		_valueX = 130.0;
		if( page == 0 ){
			_valueX = 0.0;
		}
		_window.setSizeX( WINDOW_W );
		_window.setSizeY( h );
		_textTitle.setTransY( _firstY + 40.0 );
		_textTitle.setText( _titles[ page ] );
		_textMenu.setTransX( -20.0 );
		_textMenu.setTransY( _firstY + 11.0 );
		_textMenu.setSizeX( 250.0 );
		_textMenu.setSizeY( _visible * ROW_STEP );
		_textValue.setTransX( _valueX );
		_textValue.setTransY( _firstY - ( _visible - 1 ) * ROW_STEP / 2.0 + VALUE_RAISE );
		_textValue.setSizeX( page == 0 ? 400.0 : 220.0 );
		_textValue.setSizeY( _visible * ROW_STEP );
		_textValue.setFontSizeX( 22.0 );
		_textValue.setFontSizeY( 22.0 );
		_textHelp.setTransY( _firstY - ( _visible - 1 ) * ROW_STEP - 24.0 );
		_textHelp.setSizeX( WINDOW_W - 60.0 );
		_paneCursorL.setTransX( -( WINDOW_W / 2.0 - 36.0 ) );
		_paneCursorM.setTransX( -( WINDOW_W / 2.0 - 40.0 ) );
		_paneCursorM.setSizeX( WINDOW_W - 94.0 );
		_paneCursorR.setTransX( WINDOW_W / 2.0 - 50.0 );
		scrollToSelect();
		updateRows( "get", "" );
	}
	function	scrollToSelect()
	{
		if( _sel < _top ){
			_top = _sel;
		}
		if( _sel >= _top + _visible ){
			_top = _sel - _visible + 1;
		}
		local maxTop = _rows.len() - _visible;
		if( maxTop < 0 ){
			maxTop = 0;
		}
		if( _top > maxTop ){
			_top = maxTop;
		}
	}
	function	valueKey( row )
	{
		switch( row.key ){
			case "camera_ud":
				return _bCameraUDReverse ? "=Inverted" : "=Normal";
			case "camera_lr":
				return _bCameraLRReverse ? "=Inverted" : "=Normal";
		}
		return row.key;
	}
	function	updateRows( op, target )
	{
		local labels = "";
		local keys = "";
		for( local i = 0; i < _visible; i++ ){
			local index = _top + i;
			if( i > 0 ){
				labels += "\n\n";
				keys += ",";
			}
			if( index < _rows.len() ){
				labels += _rows[ index ].label;
				keys += valueKey( _rows[ index ] );
			}
			else{
				keys += "=";
			}
		}
		_textMenu.setText( labels );
		_textValue.setText( "#lk:" + op + ":" + target + ":" + keys );
		updateSelect();
	}
	function	updateSelect()
	{
		local y = _firstY - ( _sel - _top ) * ROW_STEP;
		_paneCursorUD.setTransY( y );
		_textHelp.setText( _rows[ _sel ].help );
		local showArrows = ( _page != 0 );
		_arrowL.setVisible( showArrows );
		_arrowR.setVisible( showArrows );
		_arrowL.setTrans( _valueX - 100.0, y );
		_arrowR.setTrans( _valueX + 100.0, y );
		local showT = ( _top > 0 );
		local showB = ( _top + _visible < _rows.len() );
		if( showT && !_arrowT.isVisible() ){
			_arrowT.playAnime();
		}
		if( showB && !_arrowB.isVisible() ){
			_arrowB.playAnime();
		}
		_arrowT.setVisible( showT );
		_arrowB.setVisible( showB );
		_arrowT.setTrans( WINDOW_W / 2.0 - 24.0, _firstY );
		_arrowB.setTrans( WINDOW_W / 2.0 - 24.0, _firstY - ( _visible - 1 ) * ROW_STEP );
	}
	function	changeValue( step )
	{
		local row = _rows[ _sel ];
		switch( row.key ){
			case "camera_ud":
				_bCameraUDReverse = ( step > 0 );
				::Setting.setCameraUDReverse( _bCameraUDReverse );
				updateRows( "get", "" );
				break;
			case "camera_lr":
				_bCameraLRReverse = ( step > 0 );
				::Setting.setCameraLRReverse( _bCameraLRReverse );
				updateRows( "get", "" );
				break;
			default:
				updateRows( step > 0 ? "next" : "prev", row.key );
				break;
		}
		if( step > 0 ){
			_arrowR.playAnime();
		}
		else{
			_arrowL.playAnime();
		}
		playCursorSE();
	}
	function	waitSelect()
	{
		_bWait = true;
	}
	function	isWait()
	{
		return _bWait;
	}
	function	lkMouse( pm, hover, click )
	{
		// The mouse (menu_mouse.nut): a row under it is selected; on a category page a click changes
		// the value (on the left arrow the other way) instead of going back. True when a click there
		// is A.
		if( !_bWait ){
			return false;
		}
		local p = ::lkMouseAt( pm, _paneCursorUD, true );
		if( p == null || !p[2] || p[0] < -WINDOW_W / 2.0 || p[0] > WINDOW_W / 2.0 ){
			return false;
		}
		local f = ( _firstY + ROW_STEP / 2.0 - p[1] ) / ROW_STEP;
		if( f < 0.0 ){
			return false;
		}
		local row = f.tointeger();
		local target = _top + row;
		if( row >= _visible || target >= _rows.len() ){
			return false;
		}
		if( hover ){
			local mm = getMenuManager();
			local guard = 0;
			while( _sel != target && guard < 16 ){
				mm.handleAction( ( target < _sel ) ? ::MENU_ACTION_UP : ::MENU_ACTION_DOWN );
				guard++;
			}
		}
		if( _sel != target ){
			return false;
		}
		if( _page == 0 ){
			return true;
		}
		if( click ){
			local left = ( p[0] > _valueX - 140.0 && p[0] < _valueX - 60.0 );
			getMenuManager().handleAction( left ? ::MENU_ACTION_LEFT : ::MENU_ACTION_RIGHT );
		}
		return false;
	}
	function	handleUI( action )
	{
		if( !_bWait ){
			return;
		}
		local count = _rows.len();
		if( MENU_ACTION_UP == action ){
			_sel = sqLoop( _sel - 1, 0, count - 1 );
			local prevTop = _top;
			scrollToSelect();
			if( prevTop != _top ){
				updateRows( "get", "" );
			}
			else{
				updateSelect();
			}
			playCursorSE();
		}
		else
		if( MENU_ACTION_DOWN == action ){
			_sel = sqLoop( _sel + 1, 0, count - 1 );
			local prevTop = _top;
			scrollToSelect();
			if( prevTop != _top ){
				updateRows( "get", "" );
			}
			else{
				updateSelect();
			}
			playCursorSE();
		}
		else
		if( MENU_ACTION_LEFT == action ){
			if( _page != 0 ){
				changeValue( -1 );
			}
		}
		else
		if( MENU_ACTION_RIGHT == action ){
			if( _page != 0 ){
				changeValue( 1 );
			}
		}
		else
		if( MENU_ACTION_OK == action ){
			playSelectSE();
			if( _page == 0 ){
				_mainSel = _sel;
				openPage( _sel + 1 );
			}
			else{
				openPage( 0 );
			}
		}
		else
		if( MENU_ACTION_CANCEL == action ){
			playCancelSE();
			if( _page == 0 ){
				updateSetting();
				close();
			}
			else{
				openPage( 0 );
			}
		}
	}
}
