"""Render a private Kubernetes release as JSON. No cluster credentials or API calls."""
import argparse
import json
import re


def render(image,host,cap,opening=False,invite=False,resend=False,model_image=None,model=None,embed=None):
    if opening and invite:
        raise ValueError("Choose one registration mode")
    if not re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}",image):
        raise ValueError("Use an immutable container digest")
    if not re.fullmatch(r"[a-z0-9][a-z0-9.-]{1,251}[a-z0-9]",host) or "." not in host or ".." in host:
        raise ValueError("Expected a DNS name")
    if not 1<=cap<=1000000:
        raise ValueError("A positive beta account cap is required")
    if any(v is not None for v in (model_image,model,embed)):
        if not re.fullmatch(r"[a-z0-9][a-z0-9./:_-]*@sha256:[0-9a-f]{64}",model_image or ""):
            raise ValueError("Pin the local model server image by digest")
        if not all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._:/-]{0,127}",v or "") for v in (model,embed)):
            raise ValueError("Supply both model names")
    items=[]
    def add(api,kind,name,spec):
        items.append(dict(apiVersion=api,kind=kind,metadata=dict(name=name),spec=spec))
    for role in ("api","worker"):
        api=role=="api"
        name="twinstagram-"+role
        labels={"app":name}
        selector=dict(matchLabels=labels)
        env={"TWIN_ENV":"production","TWIN_HOSTS":host,"TWIN_ACCOUNT_CAP":str(cap),
             "TWIN_POOL_SIZE":"5" if api else "2","TWIN_REGISTRATION":"open" if opening else "invite" if invite else "paused",
             "TWIN_SIMULATE_PLUS":"0"}
        if api and model_image:
            env.update(TWIN_MODEL=model,TWIN_EMBED_MODEL=embed)
        variables=[dict(name=k,value=v) for k,v in env.items()]
        for key in ["TWIN_DATABASE_URL","TWIN_REDIS_URL"]+(["TWIN_METRICS_TOKEN"] if api else []):
            variables.append(dict(name=key,valueFrom=dict(secretKeyRef=dict(name="twinstagram-runtime",key=key))))
        if resend:
            for key in ("TWIN_MAIL_KEY","TWIN_SMTP_FROM","TWIN_RESEND_KEY"):
                variables.append(dict(name=key,valueFrom=dict(secretKeyRef=dict(name="twinstagram-mail",key=key))))
        container=dict(name=role,image=image,env=variables,
            securityContext=dict(allowPrivilegeEscalation=False,readOnlyRootFilesystem=True,capabilities=dict(drop=["ALL"])),
            resources=dict(requests=dict(cpu="500m",memory="512Mi"),limits=dict(cpu="2",memory="2Gi")),
            volumeMounts=[dict(name="scratch",mountPath="/tmp")])
        if api:
            container["ports"]=[dict(name="http",containerPort=8000)]
            for probe,path,threshold in [("startupProbe","/livez",36),("livenessProbe","/livez",6),("readinessProbe","/healthz",2)]:
                container[probe]=dict(periodSeconds=5,timeoutSeconds=3,failureThreshold=threshold,
                    httpGet=dict(path=path,port="http",httpHeaders=[dict(name="Host",value=host)]))
        else:
            container["command"]=["python","worker.py"]
            for probe,threshold in (("startupProbe",18),("readinessProbe",2),("livenessProbe",6)):
                container[probe]=dict(exec={"command":["python","worker_probe.py"]},
                                      periodSeconds=10,timeoutSeconds=4,failureThreshold=threshold)
        pod=dict(automountServiceAccountToken=False,terminationGracePeriodSeconds=60,
            securityContext=dict(runAsNonRoot=True,runAsUser=10001,seccompProfile=dict(type="RuntimeDefault")),
            volumes=[dict(name="scratch",emptyDir=dict(sizeLimit="1Gi"))],containers=[container],
            topologySpreadConstraints=[dict(maxSkew=1,topologyKey="kubernetes.io/hostname",
                                            whenUnsatisfiable="ScheduleAnyway",labelSelector=selector)])
        if api and model_image:
            # Operator-built image with both models preloaded. No runtime model downloads.
            probe=dict(exec={"command":["ollama","list"]},timeoutSeconds=5,periodSeconds=15)
            pod["volumes"].append(dict(name="model-temp",emptyDir=dict(sizeLimit="2Gi")))
            pod["containers"].append(dict(name="ollama",image=model_image,command=["ollama","serve"],
                env=[dict(name="OLLAMA_HOST",value="127.0.0.1:11434"),dict(name="HOME",value="/tmp"),
                     dict(name="OLLAMA_MODELS",value="/models")],
                securityContext=container["securityContext"],
                resources=dict(requests=dict(cpu="1",memory="2Gi"),limits=dict(cpu="4",memory="6Gi")),
                volumeMounts=[dict(name="model-temp",mountPath="/tmp")],
                readinessProbe=probe,livenessProbe=dict(probe,failureThreshold=6)))
        add("apps/v1","Deployment",name,dict(replicas=2 if api else 1,selector=selector,
            strategy=dict(type="RollingUpdate",rollingUpdate=dict(maxUnavailable=0,maxSurge=1)) if api else dict(type="Recreate"),
            template=dict(metadata=dict(labels=labels),spec=pod)))
        if api:
            add("v1","Service",name,dict(type="ClusterIP",selector=labels,ports=[dict(port=80,targetPort="http")]))
            add("policy/v1","PodDisruptionBudget",name,dict(minAvailable=1,selector=selector))
            add("autoscaling/v2","HorizontalPodAutoscaler",name,dict(
                scaleTargetRef=dict(apiVersion="apps/v1",kind="Deployment",name=name),
                minReplicas=2,maxReplicas=6,metrics=[dict(type="Resource",resource=dict(name="cpu",
                    target=dict(type="Utilization",averageUtilization=65)))]))
    return dict(apiVersion="v1",kind="List",items=items)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image",required=True)
    parser.add_argument("--host",required=True)
    parser.add_argument("--cap",type=int,required=True)
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument("--open-registration",action="store_true")
    modes.add_argument("--invite-only",action="store_true")
    parser.add_argument("--resend",action="store_true")
    parser.add_argument("--model-image")
    parser.add_argument("--model")
    parser.add_argument("--embed")
    args=parser.parse_args()
    print(json.dumps(render(args.image,args.host,args.cap,args.open_registration,args.invite_only,args.resend,args.model_image,args.model,args.embed),indent=2))
