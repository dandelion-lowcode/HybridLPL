grammar MerlinA_Relational_txt_m_DefaultValueSupport
Column_m_DefaultValueSupport returns Column: 'column_m_DefaultValueSupport' name=ID '{' 'default' default=STRING '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
