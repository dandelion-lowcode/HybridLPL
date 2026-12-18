grammar CaponePL_PetriNets_txt_IntTokens
Place_IntTokens returns Place: 'place_IntTokens' name=ID '{' 'tokens' tokens=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
