grammar CaponeCS_Factories_txt_SimpleLink
Machine_SimpleLink returns Machine: 'Machine' name=ID ':' ('From' inps+=[Conveyor:ID] ('and' inps+=[Conveyor:ID])*)? ('To' outs+=[Conveyor:ID] ('and' outs+=[Conveyor:ID])*)? 'end';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
