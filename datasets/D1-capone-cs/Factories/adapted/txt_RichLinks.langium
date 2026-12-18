grammar CaponeCS_Factories_txt_RichLinks
Machine_RichLinks returns Machine: 'Machine' name=ID ':' 'end';
Link_From returns Link: 'From' to=[Conveyor:ID];
Link_To returns Link: 'To' to=[Conveyor:ID];
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal ML_COMMENT: /\/\*[\s\S]*?\*\//;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
