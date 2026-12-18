grammar MerlinEx_PetriNetsSimple_txt_m_Simple
Place_m_Simple returns Place: 'place_m_Simple' name=ID '{' 'itokens' itokens=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
