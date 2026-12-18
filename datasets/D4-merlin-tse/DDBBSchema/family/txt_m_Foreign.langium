grammar MerlinTSE_DDBBSchema_txt_m_Foreign
ForeignKey returns ForeignKey: 'foreignKey' '{' 'references' references=[Table:ID] 'columns' columns+=[Column:ID] (',' columns+=[Column:ID])* '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
