grammar MerlinTSE_RoleBasedModelling_txt_m_CompartmentInheritance
CompartmentInheritance returns CompartmentInheritance: 'compartmentInheritance' name=ID '{' 'super' super=[CompartmentType:ID] 'sub' sub=[CompartmentType:ID] '}';
hidden terminal WS: /\s+/;
terminal ID: /[_a-zA-Z][\w_]*/;
terminal STRING: /"(\\.|[^"\\])*"/;
terminal INT returns number: /[0-9]+/;
hidden terminal SL_COMMENT: /\/\/[^\n\r]*/;
