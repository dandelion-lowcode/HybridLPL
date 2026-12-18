grammar MerlinTSE_DDBBSchema_txt_m_OpenSimple
Column_m_OpenSimple returns Column: 'column_m_OpenSimple' name=ID '{' ('stype' stype=STRING)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
