grammar MerlinTSE_DDBBSchema_txt_m_Primary
Table_m_Primary returns Table: 'table_m_Primary' name=ID '{' ('keyColumns' keyColumns+=[Column:ID] (',' keyColumns+=[Column:ID])*)? '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
