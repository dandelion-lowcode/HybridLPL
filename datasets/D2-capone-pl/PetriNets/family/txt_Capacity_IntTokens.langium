grammar CaponePL_PetriNets_txt_Capacity_IntTokens
Place_Capacity_IntTokens returns Place: 'place_Capacity_IntTokens' name=ID '{' 'capacity' capacity=INT 'tokens' tokens=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
