grammar MerlinEx_PetriNets_txt_m_Simple_m_Bounded
Place_m_Simple_m_Bounded returns Place: 'place_m_Simple_m_Bounded' name=ID '{' 'itokens' itokens=INT 'bound' bound=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
