grammar CaponeCS_Factories_txt_LinkSpill
Link_From_LinkSpill returns Link: 'From' to=[Conveyor:ID] ',' 'loss' ':' lossProb=NUMBER '%';
Link_To_LinkSpill returns Link: 'To' to=[Conveyor:ID] ',' 'loss' ':' lossProb=NUMBER '%';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
terminal NUMBER returns number: /-?[0-9]+(\.[0-9]+)?/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
