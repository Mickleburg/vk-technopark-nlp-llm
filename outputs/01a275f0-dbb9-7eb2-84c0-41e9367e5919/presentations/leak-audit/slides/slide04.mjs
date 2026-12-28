import {sheet,teal,muted,paper,dark} from './base.mjs';
export async function slide04(p,c){
 const {s,t,footer}=sheet(p,c,4,'UML. Диаграмма компонентов','Кто выбирает следующий эксперимент');
 const box=(key,label,x,y,w,active=false)=>t(key,'«component»\n'+label,x,y,w,128,22,{bold:true,align:'center',fill:active?teal:'#EBF3F3',color:active?paper:dark,line:c.line(active?teal:'#9EB9B9',1.5),insets:{left:7,right:7,top:3,bottom:3}});
 const app=box('ui','Flask\nЗагрузка CSV и отчёт',64,198,294);
 const agent=box('controller','Контроллер\nИстория экспериментов',465,198,350,true);
 const llm=box('planner','Qwen3 0.6B\nВыбор действия',922,198,294);
 const tools=box('experiments','scikit-learn\nОбучение и ROC-AUC',465,446,350);
 function uses(a,b,fromSide='right',toSide='left'){
 s.shapes.connect(a,b,{kind:'straight',fromSide,toSide,line:c.line(dark,2.4,'dashed'),tail:{type:'arrow',width:'lg',length:'lg'}});
 }
 uses(app,agent);uses(agent,llm);uses(agent,tools,'bottom','top');
 t('screen','Первым исключаем признак с самой высокой ROC-AUC отдельного дерева.',64,423,347,171,23,{color:muted});
 t('history','Qwen получает результаты прошлых шагов и список доступных проверок.',875,423,339,171,23,{color:muted});
 footer('Стрелки показывают зависимости компонентов. За один запуск мы проверяем до трёх столбцов и один раз меняем разбиение.');
 return s;
}
