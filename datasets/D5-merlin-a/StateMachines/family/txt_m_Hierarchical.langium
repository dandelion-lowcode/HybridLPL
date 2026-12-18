grammar MerlinA_StateMachines_txt_m_Hierarchical
OrthogonalRegion returns OrthogonalRegion: 'orthogonalRegion' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
