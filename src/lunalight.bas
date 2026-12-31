  10 rem save"luna081426",8,1
  20 clr:printchr$(8):poke56576,(peek(56576)and252)or1:poke648,132:poke53272,20:rv$="luna2":bl$="                                        "
  25 dimpx(5),pw(5),py(5),pb(5),rf(5),ph(5),h(39)
  30 sys30720:sys30208:gosub1020:sys30211:gosub990
  40 poke55,0:poke56,160:poke53269,0:poke53272,18:print"{clr}":v=53248:s=54272:c$="{left} ":poke53280,11:poke53281,0:sn=34272:bc=21504:rb=31744:rz=1
  50 t1$="{rvon}vel {rvof} ":t2$="{rvon}fuel{rvof} ":t3$="{rvon}horz{rvof} ":ep=250:hp=-20:tb=36672
  60 pn=34808:fe=1000:fu=fe:nm=4:nf=.:n2=25:mx=160:lv=1:gosub1100:ifamthengosub1920
  70 pokev+41,1:pokev+42,6:poke34810,253:poke34811,254
  80 pokev+4,60:pokev+5,60:pokev+6,60:pokev+7,60
  90 po=28:pp=ep:hm=hp
  91 mx=mx+8:ifmx>240thenmx=104
  92 pokev+14,mx
  95 ep=ep-23:ifep=20thenep=250
  100 hp=hp+4:ifhp>25thenhp=-25
  110 e2=.:pokev+39,0:pokev+40,0:pokev+16,fm
  112 ifamthenifpp>255thene2=1:pp=pp-256:pokev+16,fh
  120 ifn2>47thenn2=37
  130 p=187:f=246:q=8:m2=n2:n2=n2+4:pokepn,p:pokepn+1,f:pokepn+6,p+8:pokev+17,peek(v+17)or16
  135 pokev+39,12:pokev+40,0:pokev+45,8:gosub1500
  160 getz$:jv=peek(56320):ifamthen1950
  165 ifz$<>""thengosub1980
  168 if(jvand15)=15then190
  170 if(jvand15)=7thenp=p+1:ifp=190thenp=189:goto185
  172 ifp=195thenp=187:goto185
  180 if(jvand15)=11thenp=p-1:ifp=186thenp=194:goto185
  182 ifp=192thenp=193:goto185
  185 f=p+59:ifp>189thenf=p+56
  187 pokepn,p:pokepn+1,f:pokepn+6,p+8
  190 ifz$="{f1}"thenpoke33792,134:poke55296,7:goto1270
  200 iffe=.goto230
  220 if(jvand16)=.orpeek(653)thenpokev+21,255:q=8:goto240
  230 ifq=.thenm2=m2+.6:pokes+4,128:goto330
  235 q=.:m2=m2+.6:pokev+21,191:pokes+4,128:goto330
  240 pokes+24,15:pokes+5,128:pokes+6,128:pokes+1,8:pokes,200:pokes+4,129
  245 onp-186goto250,260,280,330,330,330,290,270
  250 m2=m2-.6:fe=fe-1:goto330
  260 m2=m2-.6:hm=hm+1:fe=fe-2:goto330
  270 m2=m2-.6:hm=hm-1:fe=fe-2:goto330
  280 m2=m2-.2:hm=hm+2:fe=fe-3:goto330
  290 m2=m2-.2:hm=hm-2:fe=fe-3:goto330
  330 onsgn(m2)+2goto332,350,340
  332 po=po-(.1+(-m2/20)):goto350
  340 po=po+(.1+(m2/20))
  350 onsgn(hm)+2goto360,430,400
  360 pp=pp-(-hm/4)
  370 ife2=.thenifpp<.thene2=1:pp=87+pp:pokev+16,fh:goto430
  380 ife2thenifpp<.thene2=.:pp=255+pp:pokev+16,fm
  390 goto430
  400 pp=pp+(hm/4)
  410 ife2=.thenifpp>255thene2=1:pp=pp-255:pokev+16,fh:goto430
  420 ife2thenifpp>87thene2=.:pp=pp-87:pokev+16,fm
  430 pokev,pp:pokev+1,po:pokev+2,pp:pokev+3,po
  435 ifqthenpokev+12,pp:pokev+13,po
  460 ifpo<25thenpo=25
  480 ifpo>230thenhm=10:goto1320
  500 ifm2<3thenprint"{grn}";:goto530
  510 print"{yel}";
  515 ifm2>5thenprint"{red}";
  530 print"{home}{down}{down}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"t1$
  531 print"{home}{down}{down}{down}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"int(m2);c$
  535 iffe<1thenfe=.
  540 iffe>399thenprint"{grn}";:goto570
  550 iffe<100thenprint"{red}";:goto570
  560 print"{yel}";
  570 print"{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"t2$;
  571 print"{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"fe;c$
  580 ifhm>99thenhm=98:goto610
  590 ifhm<-99thenhm=-98:goto610
  600 ifhm=.thenprint"{grn}";:goto620
  605 ifhm>-3thenifhm<3thenprint"{yel}";:goto620
  610 print"{red}";
  620 print"{home}{down}{down}{down}{down}{down}{down}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"t3$;
  621 print"{home}{down}{down}{down}{down}{down}{down}{down}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}{rght}"hm;c$
  630 ifpeek(v+31)and1thenifpo>120goto640
  635 goto160
  640 ifhm>2goto1320
  641 ifhm<-2goto1320
  642 ifp<>187goto1320
  644 ifint(m2)>5goto1320
  649 pf=int(pp)+12:ife2thenpf=pf+256
  650 lz=.:fori=1to5
  660 ifpf<px(i)orpf>=px(i)+pw(i)*8then690
  670 ifabs(po-py(i))>4then690
  680 lz=i:tp=tp+pb(i):i=5
  690 next
  700 iflz=.thenxz=1:goto1320
  705 ifrf(lz)<>.andfe<=399thenfe=1000:e7=1
  706 gosub1700:goto720
  710 nm=nm-1:n2=n2-7:lz=.
  720 pokev+21,29:pokev+16,fm:gosub1210
  730 pokes+4,128:poke679,26:sys30732
  740 iflz>0thencx=px(lz)+pw(lz)*4:ifabs(pf-cx)<3thenbs=int(pb(lz)*2/3)
  752 tp=tp-abs(int(m2))*30
  753 tp=tp-abs(hm)*30
  754 tp=tp-(fu-fe)
  755 tp=tp+bs
  760 pt=pt+tp:ifpt<1thenpt=.
  770 ifcrthengosub1900
  775 bs=bs-(fu-fe):ifbs>.thena$="{cyn} "+str$(bs)+" bonus":gosub982
  778 a$="{cyn}"+str$(int(tp))+" points":gosub982
  780 ife7thene7=.:a$="{lgrn}fuel tanks full":gosub982
  785 ifnm<.orfe<1thennf=1:nm=.
  790 ifnf=1thena$="{rvof}{orng}game over":ep=250:hp=-20:ifpt>hsthenifam=.thenhs=pt:gosub1500
  792 ifnfthenifamthennf=.:gosub982:goto20
  795 ifnfgoto982
  829 rem a landing earns the next level and new ground; a crash retries this one
  830 iflz=.then835
  831 lv=lv+1:gosub1100:pokev+16,fm:pokev+21,188:gosub1500
  835 ifamthengosub1920
  836 rem park lander, fill and exhaust off-screen: 235 enables them before 430 moves them
  837 pokev+1,28:pokev+3,28:pokev+13,28
  839 rem screen sits at $8400 inside the string heap's descent; collect here
  840 tp=.:fu=fe:bs=.:gc=fre(.):poke679,10:sys30732:gosub1197:pokev+21,peek(v+21)and188:goto90
  900 rv=peek(rb+ri):ri=ri+1:return
  960 getz$
  970 ifz$="{f7}"thenpt=.:tp=.:nm=4:nf=.:fe=1000:n2=25:lv=1:gosub986:gosub1100:goto840
  980 goto960
  982 print"{rvof}{home}{down}{down}{down}{down}{down}{down}{down}{down}";spc((42-len(a$))/2);:forx=1tolen(a$):printmid$(a$,x,1);
  983 gosub990:next
  984 poke679,153:sys30732:ifnfgoto960
  986 print"{home}{down}{down}{down}{down}{down}{down}{down}{down}"bl$;:return
  987 gosub990:print"{rvof}{home}{down}{down}{down}{down}{down}{down}{down}{down}";spc((42-len(a$))/2);a$;:return
  990 forl=54272to54296:pokel,0:next
  1000 poke54296,10:poke54277,64:poke54273,17:poke54272,37:poke54276,17
  1010 poke679,1:sys30732:poke54276,16:return
  1020 am=.:poke53269,.:poke53264,.:poke53271,.:poke53278,.:poke53279,.:poke53272,18:print"{clr}":poke53280,11:poke53281,0
  1025 poke34808,187:poke34809,246:poke34810,253:poke34811,254:poke34812,243:poke34813,245:poke34814,195:poke34815,244
  1026 poke53248,124:poke53249,104:poke53250,124:poke53251,104:poke53252,44:poke53253,48:poke53254,44:poke53255,48
  1027 poke53256,160:poke53257,124:poke53258,160:poke53259,124:poke53260,124:poke53261,104:poke53262,180:poke53263,52
  1028 poke53264,0:poke53271,0:poke53276,0:poke53277,0:poke53287,1:poke53288,0:poke53289,1:poke53290,6:poke53291,1:poke53292,6:poke53293,7:poke53294,15:poke53269,255
  1030 poke214,5:print:printtab(11)"{lblu}l u n a l i g h t";
  1035 poke34043,240:poke34045,241:poke34047,242:poke34049,243:poke34051,240:poke34053,244:poke34055,245:poke34057,246:poke34059,247
  1040 poke214,15:print:print"{lblu}   mit license 1985-2026 s.hardison"
  1045 poke214,17:print:print"{lblu}        contributors:"
  1050 poke214,18:print:print"{lblu}          - t.hardison"
  1055 print"{down}";
  1060 printtab(11);
  1065 poke33836,248:poke33907,248:poke33955,248:poke34026,248:poke34118,248:poke34184,248:poke34247,248:poke34346,248:ta=ti:tm=180:ty=104:bd=1:tw=.
  1070 print"press {rvon}f7{rvof} to start"
  1071 rem announce attract mode in seconds
  1072 sl=peek(30214)+peek(30215)*256:rem printtab(7)"{lblu}attract mode in"int(sl/60+.5)"seconds"
  1074 t0=ti
  1080 gosub1092:getf$:iff$="{f7}"thenreturn
  1082 iff$<>""thent0=ti
  1084 if(peek(56320)and31)<>31thent0=ti
  1086 tt=ti-t0:iftt<.thentt=tt+5184000
  1088 iftt>=slthenam=1:return
  1090 goto1080
  1092 ifti-ta<4thenreturn
  1093 ta=ti:tw=(tw+1)and3:tm=tm+1:iftm>240thentm=144
  1094 ty=ty+bd:ifty<100orty>112thenbd=-bd
  1095 poke53262,tm:poke53249,ty:poke53251,ty:poke53261,ty
  1096 iftw>1thenpoke53269,255:poke33836,249:poke34026,249:poke34184,249:poke34247,248:return
  1097 poke53269,191:poke33836,248:poke34026,248:poke34184,248:poke34247,249:return
  1100 print"{clr}":pokev+21,0:sys30723:ri=.:a$="{lgrn}level"+str$(lv):gosub987
  1101 fori=1to26:gosub900:c=int(rv*33/256):gosub900:pk=33792+c+40*(rvand7)
  1102 pokepk,248-2*(rv>223):pokepk+bc,peek(tb+56+(rvand24)/8):next
  1103 hh=3:sg=.
  1110 forc=0to39:ifsg>0then1122
  1115 gosub900:tg=1+int(rv*12/256):gosub900:sg=3+int(rv*5/256)
  1120 iftg=hhthentg=13-hh
  1122 ds=sgn(tg-hh):gosub900:ifrv<64thends=ds*2
  1125 hh=hh+ds:ifhh<1thenhh=1
  1130 ifhh>12thenhh=12
  1132 h(c)=hh:sg=sg-1:next
  1133 forc=0to39:gosub900:ifrv<36+lv*16thenh(c)=h(c)+(rvand2)-1
  1134 ifh(c)<2thenh(c)=2
  1135 ifh(c)>12thenh(c)=12
  1136 next:px(1)=1:px(2)=9:px(3)=17:px(4)=25:px(5)=33
  1137 gosub900:ro=int(rv*5/256):fz=.
  1140 fori=1to5:gosub900:cs=px(i)+int(rv*3/256)
  1142 pw(i)=4:ce=cs+pw(i)-1:rf(i)=.
  1143 zz=i+ro:ifzz>5thenzz=zz-5
  1144 if(zz=4andlv>2)or(zz=5andlv>4)thenpw(i)=.:goto1166
  1145 ifzz=1orzz=3thengosub900:hh=9+int(rv*4/256):goto1151
  1147 ifzz=2orzz=5thengosub900:hh=3+(rvand1):goto1151
  1150 gosub900:hh=5+int(rv*4/256)
  1151 pb(i)=600:ifhh>8thenpb(i)=800
  1152 ifhh<5thenpb(i)=500:iffz=.thenrf(i)=1:fz=1:rz=i
  1153 pb(i)=pb(i)+50*lv-50:ph(i)=hh:forc=cstoce:h(c)=hh:next
  1155 ford=1to2:ifcs-d>=.thenifhh>8thenh(cs-d)=hh-d
  1157 ifce+d<40thenifhh>8thenh(ce+d)=hh-d
  1160 ifcs-d>=.thenifhh<4thenh(cs-d)=hh+d*2
  1162 ifce+d<40thenifhh<4thenh(ce+d)=hh+d*2
  1163 ifcs-d>=.thenifhh>=4andhh<=8thenh(cs-d)=hh+int(d/2)
  1164 ifce+d<40thenifhh>=4andhh<=8thenh(ce+d)=hh+int(d/2)
  1165 nextd:py(i)=242-hh*8:px(i)=24+cs*8
  1166 nexti
  1167 fori=1to5:ifpw(i)=.then1169
  1168 forc=0to3:h((px(i)-24)/8+c)=ph(i)-1:nextc
  1169 nexti
  1170 forc=1to38:ht=h(c-1):ifh(c+1)>htthenht=h(c+1)
  1172 ifh(c)>htthenh(c)=ht
  1173 next
  1174 poke214,11:print:print"{rvof}{gry1}";:fori=1to12:printbl$;:next
  1175 gb=peek(tb+4)-4:rp=rb+ri:ht=h(0):hl=ht:forc=0to39:hr=ht:ifc<39thenhr=h(c+1)
  1176 pk=sn+(13-ht)*40+c:pc=pk:sg=.:ifhl>=htthenifhr>=htthen1181
  1177 ifhl<htthensg=1-(hl<ht-1)
  1178 ifhr<htthenifsg>.thensg=5
  1179 ifhr<htthenifsg=.thensg=3-(hr<ht-1)
  1180 pokepk,peek(tb+40+sg):pokepk+bc,peek(tb+48+sg):goto1182
  1181 pokepk,peek(tb+(peek(rp)and3)):pokepk+bc,15:rp=rp+1
  1182 hl=ht:ht=ht-1:d=ht:ifd>3thend=3
  1183 fori=1tod:pc=pc+40:pokepc,gb+i*4+(peek(rp)and3):pokepc+bc,12:rp=rp+1:next
  1184 ifht<4then1188
  1185 d=ht:ifd>7thend=7
  1186 fori=4tod:pc=pc+40:pokepc,gb+i*4+(peek(rp)and3):rp=rp+1:next
  1187 ifht>7thenfori=8toht:pc=pc+40:pokepc,gb+28+(peek(rp)and3):rp=rp+1:next
  1188 rv=peek(rp):rp=rp+1:ifrv<48thend=1+int(rv/16):ifd<=htthenpokepk+d*40,251
  1189 ifsg=2orsg=4thenpokepk+40,peek(tb+40+sg)+1:pokepk+40+bc,peek(tb+48+sg)
  1190 ht=hr:nextc:ri=rp-rb
  1191 fori=1to5:ifpw(i)=.then1196
  1192 cs=int((px(i)-24)/8):ce=cs+pw(i)-1:ln=13-ph(i):pk=sn+ln*40
  1194 forc=cstoce:pokepk+c,100:pokepk+c+bc,5:pokepk+c+40,230:pokepk+c+40+bc,12:nextc
  1195 pokepk+cs+bc,7:pokepk+ce+bc,7:pokepk+cs+40,229:pokepk+ce+40,231
  1196 nexti:gosub986
  1197 fx=px(rz)-3:fm=.:iffx>255thenfm=48:fx=fx-256
  1198 fh=67+fm:fy=py(rz)-5:gosub1210
  1200 poke56295,14:poke34791,160:print"{home}":return
  1210 poke34812,243:pokev+8,fx:pokev+9,fy:pokev+43,1:pokev+23,.:pokev+28,.
  1211 poke34813,245:pokev+10,fx:pokev+11,fy:pokev+44,6
  1212 poke34815,244:pokev+14,mx:pokev+15,55:pokev+46,15:pokev+21,peek(v+21)or162
  1213 rem or162 re-arms the fill, field and module bits; 1214 the lander msb
  1214 ife2thenpokev+16,fh
  1215 return
  1270 getz$
  1280 ifz$="{f1}"thenpoke33792,160:poke55296,0:goto200
  1290 ifz$="{f7}"then20
  1300 ifz$="{home}"thenprintrv$;:stop
  1310 goto1270
 1320 pokes+4,128:forss=1to4:pokev+42+ss,7:next:pp=int(pp):pr=pp+12:pl=pp-12:cr=1
 1325 pokepn+4,203:pokepn+5,213:pokepn+6,223:pokepn+7,233
 1328 ife2thenpr=pr+256:pl=pl+256
 1330 xb=.:ifpr>255thenpr=pr-256:xb=96
 1340 pokev+10,pr:pokev+9,po-10:pokev+12,pr:pokev+15,po+10
 1350 ifpl>255thenpl=pl-256:xb=xb+144
 1360 ifpl<.thenpl=3
 1370 pokev+16,xb:pokev+14,pl:pokev+13,po+10:pokev+8,pl:pokev+11,po-10:pokev+21,252
  1380 pokev+28,240:pokev+37,11:pokev+38,2:pokev+39,0:pokev+40,0
  1390 forex=203to212:pokepn+4,ex:pokepn+5,ex+10:pokepn+6,ex+20:pokepn+7,ex+30
  1400 pokes+24,212-ex:pokes+4,129:pokes+5,15:pokes+1,5:pokes,20:poke679,6:sys30732:nextex
  1410 pokes+4,0:pokes+5,0:pokev+1,12:pokev+3,12:pokev+21,12
  1420 goto710
  1500 poke214,23:print:print"{rvon}{lblu}                                       ";
  1510 poke214,23:print:print"{rvon}{lblu} hi";hs;tab(11);"lv";lv;tab(17);"score";pt;:printtab(32);nm;"lems";
  1515 ifamthenprint"{home}{rvon}{lblu} attract "
  1520 return
  1700 pokepn+6,251:pokev+12,pp:pokev+13,po:pokev+45,15
  1705 pokev+21,peek(v+21)or64:poke679,10:sys30732:return
  1900 rem crash post-mortem: exactly one line, cause or consequence, by rng
  1902 cr=.:gosub900:ifrv<128goto1914
  1903 cv=abs(int(m2)):ch=abs(hm)
  1904 a$="{red}you rearranged the landscape"
  1906 ifxzthena$="{red}boulders are not landing pads"
  1908 ifch>2thena$="{red}you cartwheeled"+str$(ch*7)+" feet"
  1910 ifp<>187thena$="{red}lems do not land sideways"
  1912 ifcv>5thena$="{red}new crater"+str$(cv*3)+" feet deep"
  1913 xz=.:gosub982:return
  1914 cn=(cn+1+peek(162))and15:ifcn>12thencn=cn-13
  1916 restore:forx=.tocn:readq$:next
  1918 xz=.:a$="{yel}"+q$:gosub982:return
  1920 rem random demo pad; every fourth approach deliberately misses to the left
  1922 gosub900:al=1+int(rv*5/256)
  1923 ifal=akorpw(al)=.thenal=al+1+5*(al>4):goto1923
  1924 ak=al:iffe<600thenifrf(rz)thenal=rz
  1925 tx=px(al)+4:af=(af+1)and3:ifaf=.thentx=px(al)-16
  1926 ap=.:wo=.:return
  1930 rem dive leg: run for a point 80 pixels beside the pad, timed to the fall
  1932 av=14:ifpo>=98thenav=2
  1934 jn=ae+wo:aa=abs(jn):ah=int(sqr(8*aa)):ifaa<3thenah=.
  1936 ifjn*ae>.thenah=16:ifpo<97thenah=int(aa*m2/(5*(98-po))):ifah<6thenah=6
  1938 ifjn*ae<=.thenifaa<28thenjn=ae:ah=1
  1940 goto1966
  1950 rem float autopilot: dive beside the pad, j-hook up over it, one late burn
  1951 ifz$<>""or(jvand31)<>31orpeek(653)then20
  1952 ae=tx-pp:ife2thenae=ae-256
  1953 ifwo<>.then1956
  1954 wo=80:ifae>=.thenwo=-80
  1955 iftx+wo<31ortx+wo>309thenwo=-wo
  1956 aa=abs(ae):ag=py(al)-po:ifag<1thenag=1
  1957 ifap=.thenifpo>=98thenifaa<84thenap=1
  1958 ifap=1thenifaa<3thenifabs(hm)<2thenap=2
  1959 ifap=2thenifag<=(m2-3)*(m2+8)/24+4thenap=3
  1960 ifap=.then1930
  1961 jn=ae:av=60:ah=int(sqr(8*aa)):ifaa<3thenah=.
  1962 ifap=1thenav=-9:ifpo<=50thenav=.
  1963 ifap=1thenifah>6thenah=6
  1964 ifap=3thenav=3
  1966 ifah>16thenah=16
  1967 ifjn<.thenah=-ah
  1968 jt=16:ifm2>avthenjt=.
  1969 jv=15+jt:dh=ah-hm
  1970 ifdh>.thenifp<>188thenjv=7+jt:goto170
  1971 ifdh>.thenjv=15:goto170
  1972 ifdh<.thenifp<>194thenjv=11+jt:goto170
  1973 ifdh<.thenjv=15:goto170
  1974 ifp=188orp=189thenjv=11+jt:goto170
  1975 ifp<>187thenjv=7+jt
  1976 goto170
  1980 ifz$="{rght}"thenjv=(jvand16)+7
  1982 ifz$="{down}"thenjv=(jvand16)+11
  1984 return
  2100 rem crash consequences; restore indexes these by jiffy
  2102 data"salvage crews found one boot"
  2104 data"houston is billing your estate"
  2106 data"taxpayers demand an inquiry"
  2108 data"your damage deposit is forfeit"
  2110 data"next of kin have been notified"
  2112 data"underwriters call it pilot error"
  2114 data"you also flattened the flag"
  2116 data"the parked rover is now scrap"
  2118 data"another 100 megabucks well spent"
  2122 data"aux tanks are now lunar confetti"
  2124 data"your crater needs its own postcode"
  2126 data"mission control muted your channel"
  2130 data"your flight recorder just resigned"
