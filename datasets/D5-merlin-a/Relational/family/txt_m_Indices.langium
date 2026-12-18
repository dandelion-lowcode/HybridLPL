grammar MerlinA_Relational_txt_m_Indices
Index returns Index: 'index' name=ID '{' 'table' table=[Table:ID] 'columns' columns+=[Column:ID] (',' columns+=[Column:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
