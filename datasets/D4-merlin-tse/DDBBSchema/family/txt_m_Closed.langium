grammar MerlinTSE_DDBBSchema_txt_m_Closed
Column_m_Closed returns Column: 'column_m_Closed' name=ID '{' 'ctype' ctype=BASICTYPE_LITERAL '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BASICTYPE_LITERAL: /(INT|CHAR|REAL|BOOL)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
