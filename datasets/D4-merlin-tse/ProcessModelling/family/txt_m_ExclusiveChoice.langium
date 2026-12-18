grammar MerlinTSE_ProcessModelling_txt_m_ExclusiveChoice
ExclusiveChoice returns ExclusiveChoice: 'exclusiveChoice' name=ID '{' '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
