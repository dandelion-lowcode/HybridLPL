grammar CaponeCS_PetriNets_txt_Place_Capacity_ObjectTokens
Place_Capacity_ObjectTokens returns Place: 'Place' name=ID ':' 'Capacity' ':' capacity=INT 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
