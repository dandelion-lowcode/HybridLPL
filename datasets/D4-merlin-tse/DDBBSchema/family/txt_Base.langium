grammar MerlinTSE_DDBBSchema_txt_Base
Schema returns Schema: 'schema' name=ID '{' '}';
Table returns Table: 'table' name=ID '{' '}';
Column returns Column: 'column' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
