  10 rem save"luna081426",8,1
  20 sys22531:sys27907:sys25091:clr:poke53265,11:poke53280,0:printchr$(8):poke56576,(peek(56576)and252)or1:poke648,132:poke53272,20:rv$="luna2":bl$="                                        "
  25 dimpx(5),pw(5),py(5),pb(5),rf(5)
  30 sys30720:sys32768:sys26880:gosub1020:sys32774:sys26883:sys27904:gosub990
  40 poke55,0:poke56,160:poke53269,0:poke53272,18:print"{clr}":v=53248:s=54272:poke53280,11:poke53281,0:rb=31744:rz=1
  50 ep=250:hp=-20:hs=peek(30480)+256*peek(30481)+65536*peek(30482)
  60 pn=34808:fe=1000:fu=fe:df=.:nm=4:nf=.:n2=25:mx=160:lv=1:gosub1100:ifamthengosub1920
  70 pokev+41,1:pokev+42,6:poke34810,253:poke34811,254
  80 pokev+4,60:pokev+5,60:pokev+6,60:pokev+7,60
  90 po=28:pp=ep:hm=hp
  91 mx=mx+8:ifmx>216thenmx=104
  92 pokev+14,mx
  95 ep=ep-23:ifep=20thenep=250
  100 hp=hp+4:ifhp>25thenhp=-25
  110 e2=.:up=.:ct=25:pokev+39,0:pokev+40,0:pokev+16,fm
  112 ifamthenifpp>255thene2=1:pp=pp-256:pokev+16,fh
  120 ifn2>47+df/8thenn2=37+df/8
  130 p=187:f=246:q=8:m2=n2:n2=n2+4:pokepn,p:pokepn+1,f:pokepn+6,p+8:pokev+17,peek(v+17)or16
  135 poke26736,df+cg:poke26737,.:pokev+39,12:pokev+40,0:pokev+45,8:gosub1500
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
  240 pokes+24,31:pokes+5,128:pokes+6,128:pokes+1,8:pokes,200:pokes+4,129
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
  460 ifpo<ctthen3100
  480 ifpo>230thenhm=10:goto1320
  500 fv=int(m2):iffv<-99thenfv=-99
  535 fe=fe-peek(26737):iffe<1thenfe=.
  580 ifhm>99thenhm=98
  590 ifhm<-99thenhm=-98
  600 poke25862,fv+128:poke25863,hm+128:fv=int(fe/256):poke25865,fv:poke25864,fe-fv*256:sys25859
  630 ifpeek(v+31)and1thenifpo>120goto639
  635 goto160
  639 ifupthen3000
  640 ifhm>2goto1320
  641 ifhm<-2goto1320
  642 ifp<>187goto1320
  644 ifint(m2)>5goto1320
  645 gosub1330
  649 pf=int(pp)+12:ife2thenpf=pf+256
  650 lz=.:fori=1to5
  660 ifpf<px(i)orpf>=px(i)+pw(i)*8then690
  670 ifabs(po-py(i))>4then690
  680 lz=i:tp=tp+pb(i):i=5
  690 next
  700 iflz=.thenxz=1:goto1320
  701 rem both feet must touch the pad; 1: the right one missed it, 2: the left
  702 ht=pf-px(lz)-15.5:ifabs(ht)>6.5thensk=2+(ht>0):goto706
  705 ifrf(lz)<>.andfe<=399+df*3thenfe=1000:e7=1
  706 gosub1700:gosub1210:pokev+21,191:goto725:rem not 720, which blinks
  710 nm=nm-1:n2=n2-7:lz=.
  715 goto730:rem the explosion has already put every sprite back
  720 pokev+21,29:pokev+16,fm:gosub1210
  725 poke22534,sk:sys22528
  730 pokes+4,128:poke679,26:sys30732
  735 ifskthen1800
  740 iflz>0thencx=px(lz)+pw(lz)*4:ifabs(pf-cx)<3thenfb=150
  752 tp=tp-abs(int(m2))*30
  753 tp=tp-abs(hm)*30
  754 tp=tp-(fu-fe)
  755 tp=tp+bs
  760 pt=pt+tp:ifpt<1thenpt=.
  770 ifcrthensys27913:gosub1900
  774 rem dead centre earns fuel; bs stays 0, for line 755 is shared with the original
 775 iffbthenfe=fe+fb:fb=.:a$="{lgrn}dead centre - 150 fuel bonus":gosub982:iffe>1000thenfe=1000
  778 a$="{cyn}"+str$(int(tp))+" points":gosub982
  780 ife7thene7=.:a$="{lgrn}fuel tanks full":gosub982
  783 gosub3400
  785 ifnm<.orfe<1thennf=1:nm=.
  790 ifnf=1thena$="{rvof}{orng}game over":ep=250:hp=-20:ifpt>hsthenifam=.thenhs=pt:gosub1500
  791 ifnfthenhh=int(hs/256):poke30480,hs-hh*256:poke30482,hh/256:poke30481,hh-int(hh/256)*256
  792 ifnfthenifamthennf=.:gosub982:goto20
  795 ifnfgoto982
  829 rem a landing earns the next level and new ground; a crash retries this one
  830 sys22531:iflz=.then833
  831 df=df+6:ifdf>250thendf=250
  832 goto3200
  833 iflz=.thendf=df-3:ifdf<4*lv-4thendf=4*lv-4:ifdf>250thendf=250
  835 ifamthengosub1920
  836 rem park lander, fill and exhaust off-screen: 235 enables them before 430 moves them
  837 pokev+1,28:pokev+3,28:pokev+13,28
  839 rem screen sits at $8400 inside the string heap's descent; collect here
  840 tp=.:fu=fe:bs=.:gc=fre(.):poke679,10:sys30732:gosub1197:pokev+21,peek(v+21)and188:goto90
  900 rv=peek(rb+ri):ri=ri+1:return
  950 rem game over: a funeral march, then the title; f7 starts a new game at once
  960 sys22531:sys27907:sys25088
  965 getz$:ifz$<>"{f7}"thenifpeek(25094)then965
  967 sys25091:ifz$<>"{f7}"thengoto20
  970 sys27904:pt=.:tp=.:nm=4:nf=.:fe=1000:df=.:n2=25:lv=1:om=.:sv=.:gosub986:gosub1100:goto840
  982 ck=peek(27916):print"{rvof}{home}{down}{down}{down}{down}{down}{down}{down}{down}";spc((42-len(a$))/2);:forx=1tolen(a$):printmid$(a$,x,1);
  983 gosub990:next
  984 ifnfgoto960
  985 poke679,153:sys30732
  986 print"{home}{down}{down}{down}{down}{down}{down}{down}{down}"bl$;:return
  987 gosub990:print"{rvof}{home}{down}{down}{down}{down}{down}{down}{down}{down}";spc((42-len(a$))/2);a$;:return
  990 ifckthenpoke679,4:sys30732:return
  1000 poke54277,80:poke54278,0:poke54273,17:poke54272,37:poke54276,17
  1010 poke679,1:sys30732:poke54276,16:poke679,3:sys30732:return
  1020 am=.:print"{clr}":poke53281,0:sys32771
  1030 poke214,19:print:printtab(11)"press {rvon}f7{rvof} to start"
  1040 poke214,21:print:printtab(3)"{lblu}1985-2026 s.hardison & t.hardison";
  1071 rem announce attract mode in seconds
  1072 sl=peek(26886)+peek(26887)*256:rem printtab(7)"{lblu}attract mode in"int(sl/60+.5)"seconds"
  1074 t0=ti
  1080 getf$:iff$="{f7}"thenreturn
  1082 iff$<>""thent0=ti
  1084 if(peek(56320)and31)<>31thent0=ti
  1086 tt=ti-t0:iftt<.thentt=tt+5184000
  1088 iftt>=slthenam=1:return
  1090 goto1080
  1100 gosub3300:print"{clr}":pokev+21,0:a$="{lgrn}level"+str$(lv):gosub987:iflv>1thensys27910
  1103 sys30723:poke28931,lv+(lv>255)*(lv-255):sys37891:sys25856:ri=peek(28932)+256*peek(28933):fz=.
  1110 fori=1to5:hh=peek(28933+i):cs=peek(28938+i):pw(i)=.:rf(i)=.:ifhh=.then1160
  1142 pw(i)=4:pb(i)=600:ifhh>8thenpb(i)=800
  1152 ifhh<5thenpb(i)=500:iffz=.thenrf(i)=1:fz=1:rz=i
  1153 pb(i)=pb(i)+50*lv-50:py(i)=242-hh*8:px(i)=24+cs*8
  1160 next:poke679,45:sys30732:gosub986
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
  1300 ifz$="{home}"thensys27907:printrv$;:stop
  1310 goto1270
  1319 rem crash: 27918 is the sound, 24320 the picture; it parks the lander
  1320 cr=1:gosub1330:sys27918:sys24320:goto710
 1329 rem line 535 runs a pass late: charge the last pass here, before scoring
 1330 fe=fe-peek(26737):poke26737,.:iffe<1thenfe=.
 1331 return
  1500 poke214,23:print:print"{rvon}{lblu}                                       ";
  1510 poke214,23:print:print"{rvon}{lblu} hi";hs;tab(11);"lv";lv;tab(17);"score";pt;:printtab(32);nm;"lems";
  1515 ifamthenprint"{home}{rvon}{lblu} attract "
  1520 return
  1700 pokepn+6,251:pokev+12,pp:pokev+13,po:pokev+45,15
  1705 pokev+21,peek(v+21)or64:poke679,10:sys30732:return
  1800 rem one leg on the pad: no points, no fuel, and the lander stays there
  1805 sk=.:nm=nm-1:n2=n2-7:lz=.:sys27913
  1810 a$="{yel}one leg off - stuck on the moon":gosub982:goto785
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
  1923 ifal=akorpw(al)=.orlv>5andrf(al)thenal=al+1+5*(al>4):goto1923
  1924 ak=al:iflv<6andfe<600thenifrf(rz)thenal=rz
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
 2999 rem lifting off: the legs leave the pad, or come back down on it
 3000 ifpo<lo-6goto1320
 3002 ifm2<.goto160
 3004 ifm2>5orabs(hm)>2orp<>187orabs(pp-lx+256*(e2-lw))>8goto1320
 3006 goto3250
 3099 rem near the top: line 460 comes here, for the clamp and for docking
 3100 ifpo<25thenpo=25
 3102 ifup=.then480
 3104 dx=abs(pp+256*e2-mx):ifdx>20then480
 3106 ifdx<13thenifabs(m2)<=5thenifabs(hm)<=2thenifp=187then3120
 3108 ifpo<70goto1320
 3110 goto480
 3119 rem docked
 3120 up=.:pp=mx:po=69:e2=.:pokev+16,fm:pokev,pp:pokev+1,po:pokev+2,pp:pokev+3,po
 3122 pokes+4,128:pokev+21,191:sys27910:sv=sv+1:fe=1000
 3124 tp=500+50*lv:pt=pt+tp:gosub1500:a$="{cyn}docked   "+str$(tp)+" points":gosub982
 3126 iflv=18then3600
 3128 a$="{lgrn}crew safe"+str$(sv)+"   tank full":gosub982
 3130 goto3290
 3199 rem after a landing: the right pad, the beacon, the way back up
 3200 tg=peek(37901):iftg=.ortg=lzthen3210
 3204 a$="{yel}good landing, but not the right pad":gosub982:goto835
 3210 ifmi=3ormi=6thensys37894:a$="{yel}beacon lit":gosub982
 3212 iflv=16thena$="{lgrn}fuel tanks full":gosub982
 3220 ifmi<4ormi>5thenifmi<>6orlv<18then3290
 3230 a$="{lgrn}crew aboard":iflv=18thena$="{lgrn}now come home"
 3231 ifsfthena$=a$+" - spare fuel"
 3232 gosub982:lo=po:lx=pp:lw=e2:tp=.:bs=.:fu=fe:gc=fre(.)
 3250 up=1:ct=76:po=lo:pp=lx:e2=lw:m2=.:hm=.:p=187:f=246:q=.
 3251 ho=fm:iflwthenho=fh
 3252 pokev+16,ho:pokev,pp:pokev+1,po:pokev+2,pp:pokev+3,po:pokepn,p:pokepn+1,f:pokepn+6,p+8:pokev+45,8
 3253 poke679,1:sys30732:if(peek(56320)and16)=.orpeek(653)then3253
 3254 pokes+4,128:pokev+21,191:a$="{cyn}fire to lift off":gosub987
 3256 poke679,1:sys30732:if(peek(56320)and16)thenifpeek(653)=.then3256
 3258 gosub986:goto160
 3289 rem the next level
 3290 lv=lv+1:gosub1100:pokev+16,fm:pokev+21,188:gosub1500:goto835
 3299 rem which mission this level belongs to, and its card when it begins
 3300 mi=.:cg=.:ifam=.theniflv<19thenmi=int((lv+2)/3)
 3302 poke37900,mi:ifmi=2thencg=6
 3304 ifmi=.ormi=omthenreturn
 3306 om=mi:fe=1000:ifmi>1thennm=nm+1:ifnm>4thennm=4
 3308 poke198,.:rl=peek(56320)and16:rem fire must be let go before it closes the card
 3310 print"{clr}":pokev+21,0:sys37888:fori=1to50
 3312 poke679,8:sys30732:getz$:jv=peek(56320)and16:ifz$<>""or(rlandjv=.)theni=50
 3313 ifjvthenrl=1
 3314 next:return
 3399 rem fuel that arrives with a landing or a new lander, before line 785 ends an empty game
 3400 sf=.:ifmi=.thenreturn
 3402 ifupthenfe=1000:return
 3404 iflz=.thenreturn
 3406 tg=peek(37901):iftgtheniftg<>lzthenreturn
 3408 iflv=16or(mi<4andlv=mi*3)thenfe=1000
 3410 ifmi=4ormi=5orlv=18theniffe<500thenfe=500:sf=1
 3412 return
 3599 rem the ending: the title picture, six beacons and the way home
 3600 sys27907:pokev+21,0:print"{clr}":sys32768:sys26880:print"{clr}":poke53281,0:sys32771
 3602 poke214,19:print:printtab(7)"{yel}the moon is lit. come home."
 3604 poke214,20:print:printtab(7)"{lgrn}crew safe 6   score"pt
 3606 poke214,21:print:printtab(8)"{lblu}press {rvon}f7{rvof} to fly on"
 3610 sys37897:sys32774:sys26883:sys27904:gosub990
 3612 pokev+21,0:poke53272,18:poke53280,11:poke53281,0:gosub3620
 3614 sv=6:goto3290
 3620 pokev+39,12:pokev+40,0:pokev+41,1:pokev+42,6:poke34810,253:poke34811,254:pokev+28,.
 3622 pokev+4,60:pokev+5,60:pokev+6,60:pokev+7,60:return
