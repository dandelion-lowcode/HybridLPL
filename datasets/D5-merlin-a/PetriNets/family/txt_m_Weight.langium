grammar MerlinA_PetriNets_txt_m_Weight
ArcPT returns ArcPT: 'arcPT' '{' 'weight' weight=INT 'from' from=[Place:ID] 'to' to=[Transition:ID] '}';
ArcTP returns ArcTP: 'arcTP' '{' 'weight' weight=INT 'from' from=[Transition:ID] 'to' to=[Place:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
