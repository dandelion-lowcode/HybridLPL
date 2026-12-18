grammar MerlinA_Relational_txt_m_UniqueSupport
Column_m_UniqueSupport returns Column: 'column_m_UniqueSupport' name=ID '{' 'isUnique' isUnique=BOOLEAN '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal BOOLEAN returns boolean: /(true|false)/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
