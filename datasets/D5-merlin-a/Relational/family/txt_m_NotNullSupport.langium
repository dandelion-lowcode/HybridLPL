grammar MerlinA_Relational_txt_m_NotNullSupport
Column_m_NotNullSupport returns Column: 'column_m_NotNullSupport' name=ID '{' 'canBeNull' canBeNull=BOOLEAN '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
