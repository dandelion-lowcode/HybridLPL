grammar MerlinA_Relational_txt_m_AutoIncrementSupport
Column_m_AutoIncrementSupport returns Column: 'column_m_AutoIncrementSupport' name=ID '{' 'autoIncrement' autoIncrement=BOOLEAN '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
