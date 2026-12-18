grammar MerlinTSE_DDBBSchema_txt_m_Content
Record returns Record: 'record' '{' '}';
RecordElement returns RecordElement: 'recordElement' '{' ('value' value=STRING)? 'type' type=[Column:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
