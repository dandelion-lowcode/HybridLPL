grammar CaponePL_PetriNets_txt_Capacity
Place_Capacity returns Place: 'place_Capacity' name=ID '{' 'capacity' capacity=INT '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
