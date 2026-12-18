grammar CaponePL_StateMachines_txt_Parallel
OrthogonalRegion returns OrthogonalRegion: 'orthogonalRegion' '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
