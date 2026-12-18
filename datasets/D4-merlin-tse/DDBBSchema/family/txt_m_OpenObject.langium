grammar MerlinTSE_DDBBSchema_txt_m_OpenObject
Column_m_OpenObject returns Column: 'column_m_OpenObject' name=ID '{' 'type' type=[Type:ID] '}';
Type returns Type: 'type' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
