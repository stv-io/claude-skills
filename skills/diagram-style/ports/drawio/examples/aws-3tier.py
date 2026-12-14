#!/usr/bin/env python3
"""AWS 3-tier web app in the house style -> aws-3tier.drawio (render: ../render.sh examples/aws-3tier)."""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from drawio_house import Diagram  # noqa: E402

d = Diagram(name="3-tier web app")
d.title("3-tier web app on AWS (eu-west-1)")
d.subtitle("Only the ALB and the NAT Gateways sit in public subnets; app and data tiers are private, "
           "mirrored across two Availability Zones in VPC 10.0.0.0/16.")
d.legend(40, 130, [
    ("swatch", "aws_public", "Public subnet"),
    ("swatch", "aws_private", "Private subnet"),
    ("swatch", "outside", "Outside scope"),
    ("zone", "outside", "Grouping, not a boundary"),
    ("line", "neutral", "solid", "Request / data flow"),
    ("line", "neutral", "dotted", "Supporting call (secrets, logs)"),
])

# ---- boundaries (absolute coordinates)
cloud = d.aws_zone("aws-cloud", "cloud", 270, 190, 2060, 1250, "AWS Cloud")
edge = d.zone("edge-services", 290, 250, 280, 740, "Global / edge", role="outside", grouping=True, parent=cloud)
region = d.aws_zone("region", "region", 600, 230, 1700, 1180, "Region eu-west-1", parent=cloud)
vpc = d.aws_zone("vpc", "vpc", 760, 290, 1190, 1090, "VPC 10.0.0.0/16", parent=cloud)
az = {}
sub = {}
for i, (k, x) in enumerate([("a", 900), ("b", 1420)]):
    az[k] = d.aws_zone(f"az-{k}", "az", x, 380, 500, 970, f"Availability Zone eu-west-1{k}", parent=vpc)
    sx = x + 24
    sub[f"pub-{k}"] = d.aws_zone(f"subnet-public-{k}", "public_subnet", sx, 430, 452, 290,
                                 f"Public subnet 10.0.{i}.0/24", parent=az[k])
    sub[f"app-{k}"] = d.aws_zone(f"subnet-app-{k}", "private_subnet", sx, 760, 452, 290,
                                 f"Private app subnet 10.0.1{i}.0/24", parent=az[k])
    sub[f"data-{k}"] = d.aws_zone(f"subnet-data-{k}", "private_subnet", sx, 1090, 452, 230,
                                  f"Private data subnet 10.0.2{i}.0/24", parent=az[k])
regional = d.zone("regional-services", 1990, 760, 280, 340, "Regional services", role="outside",
                  grouping=True, parent=cloud, title_bg=d.T["ink"]["white"])

# ---- cards
d.card("users", 40, 600, 170, "Users", ["Internet clients"], role="outside", icon=("users", "general"))
d.card("route53", 310, 330, 240, "Route 53", ["DNS: app.example.com"], icon=("route_53", "networking"), parent=edge)
d.card("cloudfront", 310, 588, 240, "CloudFront", ["CDN, TLS at the edge", "AWS WAF attached"],
       icon=("cloudfront", "networking"), inline_icon=(1, "waf", "security"), parent=edge)
d.card("s3", 310, 850, 240, "Amazon S3", ["Static assets bucket"], icon=("s3", "storage"), parent=edge)
d.card("igw", 645, 612, 230, "Internet Gateway", [], icon=("internet_gateway", "networking"), parent=cloud)

d.card("nat-a", 944, 480, 210, "NAT Gateway", ["egress for 1a"], icon=("nat_gateway", "networking"),
       parent=sub["pub-a"])
d.card("nat-b", 1666, 480, 210, "NAT Gateway", ["egress for 1b"], icon=("nat_gateway", "networking"),
       parent=sub["pub-b"])
d.card("alb", 1080, 600, 560, "Application Load Balancer", ["Spans both public subnets"],
       icon=("application_load_balancer", "networking"), parent=vpc)

asg = d.aws_zone("asg", "asg", 1000, 800, 870, 220, "Auto Scaling group (web/app tier)", parent=vpc,
                 title_bg="#E6F6F7")
d.card("ec2-a", 1030, 870, 260, "Amazon EC2", ["App instances", "in eu-west-1a"], icon=("ec2", "compute"),
       parent=sub["app-a"])
d.card("ec2-b", 1470, 870, 260, "Amazon EC2", ["App instances", "in eu-west-1b"], icon=("ec2", "compute"),
       parent=sub["app-b"])

d.card("cache-a", 944, 1160, 190, "ElastiCache", ["Redis node"], icon=("elasticache", "database"),
       parent=sub["data-a"])
d.card("aurora-a", 1174, 1160, 182, "Aurora", ["RDS primary"], icon=("aurora", "database"), parent=sub["data-a"])
d.card("aurora-b", 1464, 1160, 172, "Aurora", ["Read replica"], icon=("aurora", "database"), parent=sub["data-b"])
d.card("cache-b", 1676, 1160, 190, "ElastiCache", ["Redis node"], icon=("elasticache", "database"),
       parent=sub["data-b"])

d.card("secrets", 2010, 820, 240, "Secrets Manager", ["DB credentials"], icon=("secrets_manager", "security"),
       parent=regional)
d.card("cloudwatch", 2010, 960, 240, "CloudWatch", ["Logs and metrics"], icon=("cloudwatch_2", "management"),
       parent=regional)


# ---- flows. Colour = source role: users outside, edge/public managed, private tiers owned.
def rel(box, x):  # x position on a card -> 0..1
    bx, _, bw, _ = d.boxes[box]
    return round((x - bx) / bw, 3)


d.edge("e-users-dns", "users", "route53", "outside", exit=(0.5, 0), entry=(0, 0.5), label="DNS lookup",
       label_at=-0.4, label_dx=8)
d.edge("e-users-cf", "users", "cloudfront", "outside", exit=(1, 0.5), entry=(0, 0.5), label="HTTPS",
       label_at=0, label_dx=-46, label_dy=-14)
d.edge("e-cf-s3", "cloudfront", "s3", "managed", exit=(0.5, 1), entry=(0.5, 0), label="static, via OAC",
       label_dx=8)
d.edge("e-cf-igw", "cloudfront", "igw", "managed", exit=(1, 0.5), entry=(0, 0.5))
d.edge("e-igw-alb", "igw", "alb", "managed", exit=(1, 0.5), entry=(0, 0.5), label="dynamic requests",
       label_at=0, label_dx=-45, label_dy=-14)
d.edge("e-alb-ec2a", "alb", "ec2-a", "managed", exit=(rel("alb", 1130), 1), entry=(rel("ec2-a", 1130), 0),
       label="HTTP :8080", label_at=-0.48, label_dx=8)
d.edge("e-alb-ec2b", "alb", "ec2-b", "managed", exit=(rel("alb", 1600), 1), entry=(rel("ec2-b", 1600), 0))
d.edge("e-ec2a-cache", "ec2-a", "cache-a", "owned", exit=(rel("ec2-a", 1060), 1), entry=(rel("cache-a", 1060), 0),
       label=":6379", label_at=-0.05, label_dx=8)
d.edge("e-ec2a-aurora", "ec2-a", "aurora-a", "owned", exit=(rel("ec2-a", 1240), 1),
       entry=(rel("aurora-a", 1240), 0), label="SQL :5432", label_at=-0.05, label_dx=8)
d.edge("e-ec2b-aurora", "ec2-b", "aurora-b", "owned", exit=(rel("ec2-b", 1540), 1),
       entry=(rel("aurora-b", 1540), 0))
d.edge("e-ec2b-cache", "ec2-b", "cache-b", "owned", exit=(rel("ec2-b", 1700), 1), entry=(rel("cache-b", 1700), 0))
d.edge("e-replication", "aurora-a", "aurora-b", "owned", secondary=True, exit=(0.5, 1), entry=(0.5, 1),
       points=[(1265, 1280), (1550, 1280)], label="replication", label_at=-0.62, label_dx=0, label_dy=12)
d.edge("e-ec2a-nat", "ec2-a", "nat-a", "owned", exit=(rel("ec2-a", 1060), 0), entry=(rel("nat-a", 1060), 1),
       label="outbound", label_at=-0.12, label_dx=-70)
d.edge("e-ec2b-nat", "ec2-b", "nat-b", "owned", exit=(1, 0.5), entry=(rel("nat-b", 1810), 1), points=[(1810, 929)])
d.edge("e-nata-igw", "nat-a", "igw", "managed", exit=(0, 0.5), entry=(rel("igw", 845), 0),
       points=[(845, 527)])
d.edge("e-natb-igw", "nat-b", "igw", "managed", exit=(0.5, 0), entry=(rel("igw", 815), 0),
       points=[(1771, 345), (815, 345)])
d.edge("e-asg-secrets", asg, "secrets", "owned", "dotted", secondary=True, exit=(1, round(67 / 220, 3)),
       entry=(0, 0.5))
d.edge("e-asg-cw", asg, "cloudwatch", "owned", "dotted", secondary=True, exit=(1, round(207 / 220, 3)),
       entry=(0, 0.5))

d.footer(1480,
         takeaway="Nothing in the app or data subnets is reachable from the internet: inbound traffic enters only "
                  "through CloudFront and the ALB, outbound leaves only through the NAT Gateways.",
         provenance="Illustrative: no live infrastructure. Generated by examples/aws-3tier.py with the diagram-style draw.io port.")

out = pathlib.Path(__file__).with_suffix(".drawio")
d.write(out)
print(f"wrote {out}")
