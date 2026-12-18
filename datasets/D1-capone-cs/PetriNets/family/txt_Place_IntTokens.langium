grammar CaponeCS_PetriNets_txt_Place_IntTokens
Place_IntTokens returns Place: 'Place' name=ID ':' 'Initial' 'token' 'number' ':' tokens=INT 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
